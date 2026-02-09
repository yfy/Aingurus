"""Main decision engine.

Orchestrates all sub-modules to analyze scenario data,
calculate risk scores, and make CONTINUE/PAUSE/STOP decisions.
"""

from __future__ import annotations

from typing import Any

from ..models.schemas import SignalChange, CorrelationResult, RiskAssessment, PlatformDecision
from ..models.enums import Decision, Platform, Source, Severity
from ..adapters.orchestrator import DataOrchestrator
from ..engine.correlation_engine import CorrelationEngine
from ..engine.drift_detector import DriftDetector
from .risk_scorer import RiskScorer
from .signal_taxonomy import DECISION_THRESHOLDS, ANOMALY_THRESHOLDS


# =========================================================================
# Platform-to-device mapping
# =========================================================================

_PLATFORM_DEVICES: dict[Platform, set[str]] = {
    Platform.ANDROID: {"Samsung Galaxy S24", "Samsung Galaxy A14", "Google Pixel 8"},
    Platform.IOS: {"iPhone 15", "iPhone SE", "iPad Air"},
}


class DecisionEngine:
    """Main decision engine. Orchestrates all sub-modules.

    Usage:
        engine = DecisionEngine()
        result = engine.analyze("scenario_b")
        print(result.score, result.decision)
    """

    def __init__(self) -> None:
        """Create the decision engine."""
        self.orchestrator = DataOrchestrator()
        self.scorer = RiskScorer()
        self.last_result: RiskAssessment | None = None

    def decide(self, risk_score: int) -> Decision:
        """Make a decision based on the risk score.

        0-29   -> CONTINUE
        30-59  -> PAUSE
        60-100 -> STOP

        Args:
            risk_score: Risk score in the 0-100 range.

        Returns:
            Decision enum value.
        """
        if risk_score >= 60:
            return Decision.STOP
        elif risk_score >= 30:
            return Decision.PAUSE
        return Decision.CONTINUE

    def analyze(self, scenario_name: str) -> RiskAssessment:
        """Full analysis pipeline. Runs the entire process with a single call.

        Step 1: Data loading
        Step 2: Signal changes
        Step 3: Correlation detection
        Step 4: Cohort drift analysis
        Step 5: Risk scoring
        Step 5a: Platform-specific scoring
        Step 6: Decision
        Step 7: Result

        Args:
            scenario_name: Scenario name (scenario_a, scenario_b, scenario_c).

        Returns:
            Full RiskAssessment object.
        """
        # ------------------------------------------------------------------
        # Step 1: Data loading
        # ------------------------------------------------------------------
        self.orchestrator.load_scenario(scenario_name)
        versions = self.orchestrator.get_versions()

        # ------------------------------------------------------------------
        # Step 2: Signal changes
        # ------------------------------------------------------------------
        correlation_engine = CorrelationEngine(self.orchestrator)
        signal_changes = correlation_engine.compute_signal_changes()

        # ------------------------------------------------------------------
        # Step 3: Correlation detection
        # ------------------------------------------------------------------
        correlations = correlation_engine.find_correlations(signal_changes)
        correlated_sources = correlation_engine.get_correlated_source_count(
            correlations
        )
        platform_overlap = correlation_engine.detect_platform_overlap(
            signal_changes
        )
        affected_segments = correlation_engine.get_affected_segments(
            signal_changes
        )

        # ------------------------------------------------------------------
        # Step 4: Cohort drift analysis
        # ------------------------------------------------------------------
        drift_detector = DriftDetector()
        all_metrics = self.orchestrator.get_all_metrics()
        new_metrics = [
            m
            for m in all_metrics
            if m.app_version == versions["new"]
        ]
        cohort_drifts = drift_detector.analyze_all_cohorts(
            new_metrics, versions["new"]
        )

        # Create additional SignalChange entries from drifts and append
        for drift in cohort_drifts:
            # Calculate severity
            severity = drift_detector.compute_severity(
                drift["deviation_pct"], drift["metric_name"]
            )

            # Convert platform string to enum
            try:
                drift_platform = Platform(drift["platform"])
            except ValueError:
                drift_platform = Platform.ANDROID

            # Append as new SignalChange
            drift_signal = SignalChange(
                metric_name=drift["metric_name"],
                source=Source.FIREBASE,  # Drifts mostly originate from Firebase
                platform=drift_platform,
                old_value=drift["overall_avg"],
                new_value=drift["device_avg"],
                pct_change=drift["deviation_pct"],
                severity=severity,
                segment=drift["device_model"],
            )
            signal_changes.append(drift_signal)

            # Add drift device_model to affected_segments
            if drift["device_model"] not in affected_segments:
                affected_segments.append(drift["device_model"])

        # ------------------------------------------------------------------
        # Step 5: Risk scoring
        # ------------------------------------------------------------------
        risk_score = self.scorer.calculate_risk(
            signal_changes,
            correlations,
            correlated_sources,
            platform_overlap,
        )
        affected_users = self.scorer.estimate_affected_users(
            affected_segments
        )

        # ------------------------------------------------------------------
        # Step 5a: Platform-specific scoring
        # ------------------------------------------------------------------
        platform_decisions: dict[str, PlatformDecision] = {}

        for plat in (Platform.ANDROID, Platform.IOS):
            plat_score, plat_top_signals = self.scorer.calculate_platform_risk(
                signal_changes,
                correlations,
                correlated_sources,
                platform_overlap,
                plat,
            )
            plat_decision = self.decide(plat_score)

            # Filter affected segments that belong to this platform
            plat_segments = [
                seg for seg in affected_segments
                if self._segment_belongs_to_platform(seg, plat)
            ]

            plat_affected_users = self.scorer.estimate_affected_users(plat_segments)

            platform_decisions[plat.value] = PlatformDecision(
                decision=plat_decision,
                score=plat_score,
                should_halt_rollout=(plat_decision != Decision.CONTINUE),
                top_signals=plat_top_signals,
                affected_segments=plat_segments,
                affected_users=plat_affected_users,
                recommendation=self._platform_recommendation(plat_decision, plat.value),
            )

        # Overall decision = worst case across platforms (STOP > PAUSE > CONTINUE)
        _decision_priority = {Decision.CONTINUE: 0, Decision.PAUSE: 1, Decision.STOP: 2}
        overall_decision = max(
            (pd.decision for pd in platform_decisions.values()),
            key=lambda d: _decision_priority[d],
        )
        overall_score = max(pd.score for pd in platform_decisions.values())

        # Override the overall risk score and decision with platform-derived values
        decision = overall_decision
        risk_score = overall_score

        # ------------------------------------------------------------------
        # Step 6: Decision
        # ------------------------------------------------------------------
        # (Decision already computed from platform worst-case above)

        # ------------------------------------------------------------------
        # Step 7: Result
        # ------------------------------------------------------------------
        # Find top signals (only those showing anomalies)
        anomaly_changes = [
            c for c in signal_changes
            if c.severity != Severity.NORMAL
        ]
        # Sort by impact score
        anomaly_changes.sort(
            key=lambda c: abs(c.pct_change) * _severity_multiplier(c.severity),
            reverse=True,
        )
        top_changes = anomaly_changes[:5]

        # Affected platforms (from anomalies)
        affected_platforms = list(
            {c.platform for c in anomaly_changes}
        )

        result = RiskAssessment(
            score=risk_score,
            decision=decision,
            top_signals=top_changes,
            correlations=correlations,
            affected_platforms=affected_platforms,
            affected_segments=list(set(affected_segments)),
            estimated_affected_users=affected_users,
            explanation="",  # To be filled later by Gemini
            platform_decisions=platform_decisions,
        )

        self.last_result = result
        return result

    # ------------------------------------------------------------------
    # Helper methods
    # ------------------------------------------------------------------

    @staticmethod
    def _segment_belongs_to_platform(segment: str, platform: Platform) -> bool:
        """Check whether a segment (device model) belongs to the given platform.

        Android devices: Samsung Galaxy S24, Samsung Galaxy A14, Google Pixel 8
        iOS devices: iPhone 15, iPhone SE, iPad Air

        Args:
            segment: Device model or segment name.
            platform: Target platform.

        Returns:
            True if the segment belongs to the platform.
        """
        devices = _PLATFORM_DEVICES.get(platform, set())
        return segment in devices

    @staticmethod
    def _platform_recommendation(decision: Decision, platform_name: str) -> str:
        """Generate a human-readable recommendation for a platform decision.

        Args:
            decision: Decision enum value.
            platform_name: Platform name string (e.g. "android", "ios").

        Returns:
            English recommendation text.
        """
        display_name = platform_name.upper() if platform_name == "ios" else platform_name.capitalize()

        if decision == Decision.STOP:
            return (
                f"Immediately halt the {display_name} rollout. "
                f"Critical issues detected that may severely impact users."
            )
        elif decision == Decision.PAUSE:
            return (
                f"Pause the {display_name} rollout and investigate. "
                f"Warning-level signals require attention before proceeding."
            )
        return (
            f"The {display_name} rollout may continue. "
            f"No significant issues detected for this platform."
        )

    def get_decision_summary(self) -> dict[str, Any]:
        """Return a summary dict of the last analysis result.

        This dict is used in frontend API responses and Gemini prompts.

        Returns:
            Scenario analysis summary.

        Raises:
            ValueError: If no analysis has been run yet.
        """
        if self.last_result is None:
            raise ValueError("No analysis has been run yet. Call analyze() first.")

        result = self.last_result
        info = self.orchestrator.get_scenario_info()

        top_signals = [
            {
                "metric": s.metric_name,
                "source": s.source.value,
                "change": f"{s.pct_change:+.1f}%",
                "segment": s.segment,
                "severity": s.severity.value,
            }
            for s in result.top_signals
        ]

        # Unique sources from correlations
        correlated_sources: set[str] = set()
        for corr in result.correlations:
            correlated_sources.add(corr.source_a.value)
            correlated_sources.add(corr.source_b.value)

        # Serialize platform decisions to plain dicts
        platform_decisions_serialized: dict[str, dict[str, Any]] = {}
        for plat_key, plat_dec in result.platform_decisions.items():
            platform_decisions_serialized[plat_key] = {
                "decision": plat_dec.decision.value,
                "score": plat_dec.score,
                "should_halt_rollout": plat_dec.should_halt_rollout,
                "top_signals": plat_dec.top_signals,
                "affected_segments": plat_dec.affected_segments,
                "affected_users": plat_dec.affected_users,
                "recommendation": plat_dec.recommendation,
            }

        return {
            "scenario": info.get("scenario_name", ""),
            "score": result.score,
            "decision": result.decision.value,
            "top_signals": top_signals,
            "correlation_count": len(result.correlations),
            "correlations": [
                {
                    "signal_a": corr.signal_a,
                    "signal_b": corr.signal_b,
                    "source_a": corr.source_a.value,
                    "source_b": corr.source_b.value,
                    "correlation_score": corr.correlation_score,
                    "affected_platforms": [p.value for p in corr.affected_platforms],
                }
                for corr in result.correlations
            ],
            "correlated_sources": sorted(correlated_sources),
            "affected_platforms": [p.value for p in result.affected_platforms],
            "affected_segments": result.affected_segments,
            "affected_users": result.estimated_affected_users,
            "score_breakdown": self.scorer.get_score_breakdown(),
            "platform_decisions": platform_decisions_serialized,
        }


def _severity_multiplier(severity: Severity) -> float:
    """Sorting multiplier for severity.

    Args:
        severity: Severity enum value.

    Returns:
        Sorting multiplier.
    """
    if severity == Severity.CRITICAL:
        return 2.0
    elif severity == Severity.WARNING:
        return 1.0
    return 0.0
