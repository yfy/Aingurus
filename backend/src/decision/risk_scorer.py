"""Risk score calculation engine.

Aggregates weighted signal scores, applies correlation and platform
boosts, and produces a normalized 0-100 risk score.
"""

from __future__ import annotations

import math
from typing import Any

from ..models.schemas import SignalChange, CorrelationResult
from ..models.enums import Severity, Platform, Source
from .signal_taxonomy import (
    SIGNAL_WEIGHTS,
    get_correlation_boost,
    PLATFORM_BOOST,
    ESTIMATED_USERS,
    get_default_weight,
    NORMALIZATION_K,
    BASELINE_FLOOR_SCORE,
)


# =============================================================================
# PLATFORM-SPECIFIC SCORING CONSTANTS
# =============================================================================

# Sources whose metrics are platform-specific (only affect that platform's score)
PLATFORM_SPECIFIC_SOURCES = {Source.FIREBASE, Source.DATAROID}

# Sources whose metrics affect both platforms (shared backend)
SHARED_BACKEND_SOURCES = {Source.INSTANA, Source.LOGS}

# Weight factor applied to shared backend sources when computing per-platform score
SHARED_SOURCE_WEIGHT: float = 0.12


class RiskScorer:
    """Risk score calculation engine.

    Aggregates weighted signal scores, applies correlation and platform
    boosts, and produces a normalized 0-100 risk score.

    Usage:
        scorer = RiskScorer()
        score = scorer.calculate_risk(changes, correlations, corr_count, overlap)
        top = scorer.get_top_signals(5)
    """

    def __init__(self) -> None:
        """Create a risk scorer."""
        self.signal_scores: list[dict[str, Any]] = []
        self.raw_score: float = 0.0
        self.boosted_score: float = 0.0
        self.final_score: int = 0

    def score_signal(self, change: SignalChange) -> float:
        """Calculate the raw score for a single signal change.

        Formula: abs(pct_change) / 100 * weight * severity_multiplier

        severity_multiplier:
          NORMAL  -> 0 (no score contribution)
          WARNING -> 1.0
          CRITICAL -> 2.0

        Args:
            change: Signal change.

        Returns:
            Raw signal score.
        """
        severity_multiplier = _severity_to_multiplier(change.severity)
        weight = get_default_weight(change.metric_name)
        score = abs(change.pct_change) / 100.0 * weight * severity_multiplier
        return score

    def calculate_raw_score(self, changes: list[SignalChange]) -> float:
        """Sum raw scores for all signals.

        Calls score_signal for each SignalChange and stores results
        in self.signal_scores.

        Args:
            changes: List of SignalChange objects.

        Returns:
            Total raw score.
        """
        self.signal_scores = []
        total = 0.0

        for change in changes:
            score = self.score_signal(change)
            self.signal_scores.append(
                {
                    "metric_name": change.metric_name,
                    "source": change.source.value,
                    "platform": change.platform.value,
                    "segment": change.segment,
                    "pct_change": change.pct_change,
                    "weight": get_default_weight(change.metric_name),
                    "severity": change.severity.value,
                    "score": round(score, 4),
                }
            )
            total += score

        self.raw_score = total
        return total

    def apply_correlation_boost(
        self, raw_score: float, correlated_source_count: int
    ) -> float:
        """Apply correlation boost multiplier.

        If correlated signals come from multiple sources,
        the raw score is boosted.

        Args:
            raw_score: Raw score.
            correlated_source_count: Number of unique correlated sources.

        Returns:
            Boosted score.
        """
        boost = get_correlation_boost(correlated_source_count)
        return raw_score * boost

    def apply_platform_boost(
        self, score: float, has_platform_overlap: bool
    ) -> float:
        """Apply dual-platform anomaly boost.

        If the same anomaly appears on both Android and iOS,
        an additional multiplier is applied.

        Args:
            score: Current score.
            has_platform_overlap: Are anomalies present on both platforms?

        Returns:
            Boosted score.
        """
        if has_platform_overlap:
            return score * PLATFORM_BOOST
        return score

    def normalize_score(self, score: float) -> int:
        """Normalize score to 0-100 range.

        Uses logarithmic normalization:
          normalized = min(100, int(log1p(score) * K))

        If raw score is 0 (all signals NORMAL), returns baseline floor score.

        Calibrated values (K=11):
          Scenario A (boosted~0)    -> score~5   (CONTINUE)
          Scenario B (boosted~91)   -> score~49  (PAUSE)
          Scenario C (boosted~1318) -> score~79  (STOP)

        Args:
            score: Boosted raw score.

        Returns:
            Normalized int score 0-100.
        """
        if score <= 0:
            return BASELINE_FLOOR_SCORE

        normalized = int(math.log1p(score) * NORMALIZATION_K)
        return min(100, max(0, normalized))

    def calculate_risk(
        self,
        changes: list[SignalChange],
        correlations: list[CorrelationResult],
        correlated_source_count: int,
        has_platform_overlap: bool,
    ) -> int:
        """Full risk score calculation pipeline.

        1. calculate_raw_score(changes)
        2. apply_correlation_boost(raw, correlated_source_count)
        3. apply_platform_boost(boosted, has_platform_overlap)
        4. normalize_score(final)

        Args:
            changes: List of SignalChange objects.
            correlations: List of CorrelationResult objects.
            correlated_source_count: Number of unique correlated sources.
            has_platform_overlap: Are anomalies present on both platforms?

        Returns:
            Normalized risk score 0-100.
        """
        raw = self.calculate_raw_score(changes)
        boosted = self.apply_correlation_boost(raw, correlated_source_count)
        boosted = self.apply_platform_boost(boosted, has_platform_overlap)
        self.boosted_score = boosted
        self.final_score = self.normalize_score(boosted)
        return self.final_score

    def calculate_platform_risk(
        self,
        changes: list[SignalChange],
        correlations: list[CorrelationResult],
        correlated_source_count: int,
        has_platform_overlap: bool,
        platform: Platform,
    ) -> tuple:
        """Calculate risk score for a single platform.

        Platform-specific sources (Firebase, Dataroid) are filtered to only
        include signals matching the target platform.
        Shared backend sources (Instana, Logs) are included for all platforms
        but at 0.7x weight factor on pct_change.

        Args:
            changes: Full list of SignalChange objects.
            correlations: List of CorrelationResult objects.
            correlated_source_count: Number of unique correlated sources.
            has_platform_overlap: Are anomalies present on both platforms?
            platform: Target platform (ANDROID or IOS).

        Returns:
            Tuple of (score: int, top_signals: list[dict]).
        """
        platform_scorer = RiskScorer()
        platform_changes: list[SignalChange] = []

        for change in changes:
            if change.source in PLATFORM_SPECIFIC_SOURCES:
                # Only include if platform matches
                if change.platform == platform:
                    platform_changes.append(change)
            elif change.source in SHARED_BACKEND_SOURCES:
                # Include shared sources at reduced weight
                scaled = SignalChange(
                    metric_name=change.metric_name,
                    source=change.source,
                    platform=change.platform,
                    old_value=change.old_value,
                    new_value=change.new_value,
                    pct_change=change.pct_change * SHARED_SOURCE_WEIGHT,
                    severity=change.severity,
                    segment=change.segment,
                )
                platform_changes.append(scaled)

        score = platform_scorer.calculate_risk(
            platform_changes,
            correlations,
            correlated_source_count,
            has_platform_overlap,
        )
        top = platform_scorer.get_top_signals(5)
        return score, top

    def get_top_signals(self, n: int = 5) -> list[dict[str, Any]]:
        """Return top N signals by score.

        Sorts self.signal_scores by score descending and returns top N.

        Args:
            n: Number of signals to return.

        Returns:
            List of top N signal detail dicts.
        """
        sorted_signals = sorted(
            self.signal_scores,
            key=lambda s: s["score"],
            reverse=True,
        )
        return sorted_signals[:n]

    def estimate_affected_users(
        self, affected_segments: list[str]
    ) -> int:
        """Estimate number of users in affected segments.

        Sums ESTIMATED_USERS values for each affected device/segment.

        Args:
            affected_segments: List of affected segment/device names.

        Returns:
            Estimated affected user count.
        """
        total = 0
        for segment in affected_segments:
            total += ESTIMATED_USERS.get(segment, 0)
        return total

    def get_score_breakdown(self) -> dict[str, Any]:
        """Return detailed score calculation breakdown.

        Returns:
            Dict with raw_score, boosted_score, final_score,
            signal_count, and top_signals.
        """
        return {
            "raw_score": round(self.raw_score, 4),
            "boosted_score": round(self.boosted_score, 4),
            "final_score": self.final_score,
            "signal_count": len(self.signal_scores),
            "top_signals": self.get_top_signals(5),
        }


def _severity_to_multiplier(severity: Severity) -> float:
    """Convert severity enum to score multiplier.

    Args:
        severity: Severity enum value.

    Returns:
        Multiplier (0.0, 1.0, or 2.0).
    """
    if severity == Severity.CRITICAL:
        return 2.0
    elif severity == Severity.WARNING:
        return 1.0
    return 0.0
