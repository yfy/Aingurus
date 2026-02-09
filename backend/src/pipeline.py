"""Main pipeline module. Runs the full analysis with a single function call.

API and tests use this module.

Usage:
    from src.pipeline import run_analysis
    result = run_analysis("scenario_b")
    print(result.score, result.decision)
"""

from __future__ import annotations

from .decision.decision_engine import DecisionEngine
from .models.schemas import RiskAssessment


# Singleton engine instance (avoid reloading every time)
_engine: DecisionEngine | None = None


def get_engine() -> DecisionEngine:
    """Return singleton DecisionEngine.

    Creates a new instance on first call, returns existing
    instance on subsequent calls.

    Returns:
        DecisionEngine instance.
    """
    global _engine
    if _engine is None:
        _engine = DecisionEngine()
    return _engine


def run_analysis(scenario_name: str) -> RiskAssessment:
    """Run the full analysis pipeline.

    Args:
        scenario_name: "scenario_a", "scenario_b", "scenario_c",
                       "scenario_d", or "scenario_e".

    Returns:
        RiskAssessment object (score, decision, signals, correlations, etc.)

    Raises:
        FileNotFoundError: If scenario file is not found.
    """
    engine = get_engine()
    return engine.analyze(scenario_name)


def get_summary(scenario_name: str) -> dict:
    """Return analysis result summary dict. Used for API responses.

    Runs the analysis first, then builds the summary dict.

    Args:
        scenario_name: Scenario name.

    Returns:
        Analysis summary dict.
    """
    engine = get_engine()
    engine.analyze(scenario_name)
    return engine.get_decision_summary()


def get_available_scenarios() -> list[dict]:
    """Return list of available scenarios.

    Returns:
        List of dicts with name, description, and expected_decision.
    """
    return [
        {
            "name": "scenario_a",
            "description": "Normal rollout - all metrics within baseline",
            "expected_decision": "CONTINUE",
        },
        {
            "name": "scenario_b",
            "description": "Silent degradation - cohort-based issues on budget devices",
            "expected_decision": "PAUSE",
        },
        {
            "name": "scenario_c",
            "description": "Critical failure - severe degradation across all platforms",
            "expected_decision": "STOP",
        },
        {
            "name": "scenario_d",
            "description": "Android-only failure - iOS unaffected",
            "expected_decision": "STOP",
        },
        {
            "name": "scenario_e",
            "description": "iOS-only degradation - Android unaffected",
            "expected_decision": "PAUSE",
        },
    ]
