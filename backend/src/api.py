"""AINGurus FastAPI Backend API.

AI-Assisted Application Health & Rollout Decision Layer.
All endpoints are defined here.

Running:
    uvicorn src.api:app --host 0.0.0.0 --port 8000 --reload

Swagger UI:
    http://localhost:8000/docs
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .utils.config import config
from . import pipeline
from .adapters.orchestrator import DataOrchestrator
from .models.schemas import NormalizedMetric
from .ai.gemini_client import GeminiClient
from .ai.report_generator import ReportGenerator
from .integration.teams_notifier import TeamsNotifier

logger = logging.getLogger(__name__)

# =============================================================================
# CONSTANTS
# =============================================================================

VALID_SCENARIOS: set[str] = {"scenario_a", "scenario_b", "scenario_c", "scenario_d", "scenario_e"}

MAX_SIGNAL_RECORDS: int = 500


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def _validate_scenario(scenario_name: str) -> None:
    """Validate the scenario name. Raises 404 if invalid.

    Args:
        scenario_name: Scenario name to check.

    Raises:
        HTTPException: 404 -- if scenario is not found.
    """
    if scenario_name not in VALID_SCENARIOS:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Scenario not found: {scenario_name}. "
                f"Valid scenarios: {', '.join(sorted(VALID_SCENARIOS))}"
            ),
        )


def _metric_to_dict(m: NormalizedMetric) -> dict[str, Any]:
    """Convert a NormalizedMetric Pydantic model to a JSON serializable dict.

    Enum values are converted to strings via .value,
    datetime is converted via .isoformat().

    Args:
        m: NormalizedMetric instance.

    Returns:
        JSON serializable dict.
    """
    return {
        "timestamp": m.timestamp.isoformat(),
        "app_version": m.app_version,
        "platform": m.platform.value,
        "source": m.source.value,
        "metric_name": m.metric_name,
        "metric_value": m.metric_value,
        "metric_type": m.metric_type.value,
        "device_model": m.device_model,
        "os_version": m.os_version,
        "segment": m.segment,
    }


def _classify_change_status(pct_change: float) -> str:
    """Classify status based on percentage change.

    Args:
        pct_change: Percentage change value.

    Returns:
        "normal", "warning", or "critical".
    """
    abs_change = abs(pct_change)
    if abs_change >= 50:
        return "critical"
    elif abs_change >= 15:
        return "warning"
    return "normal"


# =============================================================================
# LIFESPAN (STARTUP / SHUTDOWN)
# =============================================================================


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle manager.

    Checks scenario file existence at startup,
    logs Gemini and Teams connection status.
    """
    # --- STARTUP ---
    logger.info("AINGurus API starting...")

    # Check scenario files
    scenario_count = 0
    for scenario in sorted(VALID_SCENARIOS):
        scenario_file = config.MOCK_DATA_DIR / f"{scenario}.json"
        if scenario_file.exists():
            scenario_count += 1
        else:
            logger.warning("Scenario file not found: %s", scenario_file)

    # Gemini and Teams status
    gemini_client = GeminiClient()
    teams_notifier = TeamsNotifier()
    gemini_status = "ACTIVE" if gemini_client.is_available() else "DISABLED"
    teams_status = "ACTIVE" if teams_notifier.is_available() else "DISABLED"

    logger.info(
        "AINGurus API started. "
        "Scenarios: %d/%d, Gemini: %s, Teams: %s",
        scenario_count,
        len(VALID_SCENARIOS),
        gemini_status,
        teams_status,
    )

    yield

    # --- SHUTDOWN ---
    logger.info("AINGurus API shutting down...")


# =============================================================================
# FASTAPI APPLICATION
# =============================================================================

app = FastAPI(
    title="AINGurus API",
    description="AI-Assisted Application Health & Rollout Decision Layer",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware -- for frontend access to the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# ENDPOINT 1: Health Check
# =============================================================================


@app.get("/api/health", tags=["System"])
def health_check() -> dict[str, str]:
    """Health check.

    Verifies that the API is running.
    Used by load balancers and monitoring services.

    Returns:
        Service status, name, and version.
    """
    return {
        "status": "ok",
        "service": "aingurus-api",
        "version": "1.0.0",
    }


# =============================================================================
# ENDPOINT 2: List Scenarios
# =============================================================================


@app.get("/api/scenarios", tags=["Scenarios"])
def list_scenarios() -> list[dict[str, str]]:
    """List available scenarios.

    Returns name, description, and expected decision for each scenario.

    Returns:
        Scenario list.
    """
    try:
        return pipeline.get_available_scenarios()
    except Exception as exc:
        logger.error("Failed to retrieve scenario list: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve scenario list: {exc}",
        )


# =============================================================================
# ENDPOINT 3: Scenario Analysis
# =============================================================================


@app.post("/api/analyze/{scenario_name}", tags=["Analysis"])
def analyze_scenario(scenario_name: str) -> dict[str, Any]:
    """Run scenario analysis and return the result summary.

    Performs full analysis via the pipeline: signal changes,
    correlations, cohort drift detection, and risk scoring.

    Args:
        scenario_name: Scenario name (scenario_a, scenario_b, scenario_c, scenario_d, scenario_e).

    Returns:
        Analysis summary dict: score, decision, top_signals, correlation_count,
        correlated_sources, affected_platforms, affected_segments,
        affected_users, score_breakdown.

    Raises:
        HTTPException: 404 -- invalid scenario, 500 -- internal error.
    """
    _validate_scenario(scenario_name)

    try:
        return pipeline.get_summary(scenario_name)
    except Exception as exc:
        logger.error("Analysis error (%s): %s", scenario_name, exc)
        raise HTTPException(
            status_code=500,
            detail=f"Error during analysis: {exc}",
        )


# =============================================================================
# ENDPOINT 4: Signal List
# =============================================================================


@app.get("/api/signals/{scenario_name}", tags=["Signals"])
def get_signals(
    scenario_name: str,
    platform: Optional[str] = Query(
        default=None,
        description="Platform filter: 'android' or 'ios'",
    ),
    source: Optional[str] = Query(
        default=None,
        description="Source filter: 'firebase', 'instana', 'dataroid', 'logs'",
    ),
    version: Optional[str] = Query(
        default=None,
        description="Version filter: '12.3.1' or '12.3.2'",
    ),
) -> dict[str, Any]:
    """List raw signal metrics for a scenario.

    Returns NormalizedMetrics from all sources.
    Optional platform, source, and version filters can be applied.
    Results are limited to a maximum of 500 records.

    Args:
        scenario_name: Scenario name.
        platform: Optional platform filter.
        source: Optional source filter.
        version: Optional version filter.

    Returns:
        Metric list: scenario, total_count, filtered_count,
        filters_applied, metrics, truncated.

    Raises:
        HTTPException: 404 -- invalid scenario, 500 -- internal error.
    """
    _validate_scenario(scenario_name)

    try:
        # Load data
        orchestrator = DataOrchestrator()
        orchestrator.load_scenario(scenario_name)
        all_metrics = orchestrator.get_all_metrics()
        total_count = len(all_metrics)

        # Filtering
        filtered = all_metrics

        if platform is not None:
            filtered = [
                m for m in filtered
                if m.platform.value == platform.lower()
            ]

        if source is not None:
            filtered = [
                m for m in filtered
                if m.source.value == source.lower()
            ]

        if version is not None:
            filtered = [
                m for m in filtered
                if m.app_version == version
            ]

        filtered_count = len(filtered)

        # Apply limit (max 500)
        truncated = filtered_count > MAX_SIGNAL_RECORDS
        limited = filtered[:MAX_SIGNAL_RECORDS]

        # Convert to dict
        metrics_list = [_metric_to_dict(m) for m in limited]

        return {
            "scenario": scenario_name,
            "total_count": total_count,
            "filtered_count": filtered_count,
            "filters_applied": {
                "platform": platform,
                "source": source,
                "version": version,
            },
            "metrics": metrics_list,
            "truncated": truncated,
        }

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"Scenario file not found: {scenario_name}",
        )
    except Exception as exc:
        logger.error("Signal list error (%s): %s", scenario_name, exc)
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving signal list: {exc}",
        )


# =============================================================================
# ENDPOINT 5: AI Explanation
# =============================================================================


@app.post("/api/explain/{scenario_name}", tags=["AI"])
def explain_scenario(scenario_name: str) -> dict[str, Any]:
    """Generate an AI-powered detailed report for a scenario.

    Uses AI explanation if Gemini API is available, otherwise uses
    fallback template. Always returns a consistent report dict.

    Args:
        scenario_name: Scenario name.

    Returns:
        Full report dict: scenario, score, decision, explanation,
        short_summary, gemini_used, top_signals, correlations,
        affected_platforms, affected_segments, affected_users.

    Raises:
        HTTPException: 404 -- invalid scenario, 500 -- internal error.
    """
    _validate_scenario(scenario_name)

    try:
        generator = ReportGenerator()
        report = generator.generate_full_report(scenario_name)
        return report
    except Exception as exc:
        logger.error("Explanation generation error (%s): %s", scenario_name, exc)
        raise HTTPException(
            status_code=500,
            detail=f"Error generating explanation: {exc}",
        )


# =============================================================================
# ENDPOINT 6: Teams Notification
# =============================================================================


@app.post("/api/notify/{scenario_name}", tags=["Integration"])
def notify_teams(scenario_name: str) -> dict[str, Any]:
    """Send scenario analysis result to Teams.

    First generates the full report, then sends it as an
    Adaptive Card via Teams Incoming Webhook.
    Returns failure info without raising an error if webhook URL is not set.

    Args:
        scenario_name: Scenario name.

    Returns:
        Notification result: scenario, notification_sent, reason, decision, score.

    Raises:
        HTTPException: 404 -- invalid scenario, 500 -- internal error.
    """
    _validate_scenario(scenario_name)

    try:
        # Generate report
        generator = ReportGenerator()
        report = generator.generate_full_report(scenario_name)

        # Send to Teams
        notifier = TeamsNotifier()
        result = notifier.send_notification(report)

        return {
            "scenario": scenario_name,
            "notification_sent": result.get("success", False),
            "reason": result.get("reason", "Success")
            if not result.get("success", False)
            else "Success",
            "decision": report.get("decision", "CONTINUE"),
            "score": report.get("score", 0),
        }

    except Exception as exc:
        logger.error("Teams notification error (%s): %s", scenario_name, exc)
        raise HTTPException(
            status_code=500,
            detail=f"Error sending Teams notification: {exc}",
        )


# =============================================================================
# ENDPOINT 7: Signal Comparison (Version Comparison)
# =============================================================================


@app.get("/api/comparison/{scenario_name}", tags=["Analysis"])
def get_comparison(
    scenario_name: str,
    platform: Optional[str] = Query(
        default=None,
        description="Platform filter: 'android' or 'ios'",
    ),
) -> dict[str, Any]:
    """Compare metrics between old and new versions.

    Returns old and new average values, percentage change,
    and status classification (normal/warning/critical) for each metric.

    Args:
        scenario_name: Scenario name.
        platform: Optional platform filter.

    Returns:
        Comparison result: scenario, versions, comparisons.

    Raises:
        HTTPException: 404 -- invalid scenario, 500 -- internal error.
    """
    _validate_scenario(scenario_name)

    try:
        # Load data
        orchestrator = DataOrchestrator()
        orchestrator.load_scenario(scenario_name)

        # Versions
        versions = orchestrator.get_versions()

        # Comparison
        comparisons = orchestrator.get_version_comparison_all()

        # Platform filter
        if platform is not None:
            comparisons = [
                c for c in comparisons
                if c["platform"] == platform.lower()
            ]

        # Add status to each comparison
        for comp in comparisons:
            comp["status"] = _classify_change_status(comp["pct_change"])

        return {
            "scenario": scenario_name,
            "versions": versions,
            "comparisons": comparisons,
        }

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"Scenario file not found: {scenario_name}",
        )
    except Exception as exc:
        logger.error(
            "Comparison error (%s): %s", scenario_name, exc
        )
        raise HTTPException(
            status_code=500,
            detail=f"Error during comparison: {exc}",
        )


# =============================================================================
# ENDPOINT 8: System Status
# =============================================================================


@app.get("/api/status", tags=["System"])
def system_status() -> dict[str, Any]:
    """System status check.

    Returns API, Gemini API, and Teams webhook statuses,
    loaded scenario count, and environment info.

    Returns:
        System status dict: api, gemini_available, teams_available,
        scenarios_loaded, environment.
    """
    try:
        gemini_client = GeminiClient()
        teams_notifier = TeamsNotifier()

        # Count scenario files
        scenarios_loaded = sum(
            1
            for s in VALID_SCENARIOS
            if (config.MOCK_DATA_DIR / f"{s}.json").exists()
        )

        return {
            "api": "ok",
            "gemini_available": gemini_client.is_available(),
            "teams_available": teams_notifier.is_available(),
            "scenarios_loaded": scenarios_loaded,
            "environment": config.ENVIRONMENT,
        }

    except Exception as exc:
        logger.error("System status error: %s", exc)
        return {
            "api": "error",
            "gemini_available": False,
            "teams_available": False,
            "scenarios_loaded": 0,
            "environment": config.ENVIRONMENT,
        }
