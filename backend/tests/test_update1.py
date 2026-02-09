"""Update 1 Test Suite: Platform-Independent Decisions and Scenarios D/E.

Tests platform-specific risk scoring, per-platform decisions,
and the two new scenarios (D: Android-only failure, E: iOS-only degradation).

Run:
    cd backend
    python -m pytest tests/test_update1.py -v -s
"""

import pytest

from src.pipeline import run_analysis, get_summary, get_available_scenarios
from src.decision.decision_engine import DecisionEngine
from src.decision.risk_scorer import RiskScorer
from src.models.enums import Decision, Platform, Source, Severity
from src.models.schemas import SignalChange, PlatformDecision


class TestPlatformDecisions:
    """Platform-independent decision tests."""

    def test_risk_assessment_has_platform_decisions(self) -> None:
        """RiskAssessment should contain platform_decisions dict."""
        result = run_analysis("scenario_a")
        assert hasattr(result, "platform_decisions")
        assert isinstance(result.platform_decisions, dict)
        assert "android" in result.platform_decisions
        assert "ios" in result.platform_decisions

    def test_platform_decision_structure(self) -> None:
        """Each PlatformDecision should have required fields."""
        result = run_analysis("scenario_b")
        for plat_name, pd in result.platform_decisions.items():
            assert isinstance(pd, PlatformDecision)
            assert 0 <= pd.score <= 100
            assert pd.decision in [Decision.CONTINUE, Decision.PAUSE, Decision.STOP]
            assert isinstance(pd.should_halt_rollout, bool)
            assert isinstance(pd.top_signals, list)
            assert isinstance(pd.affected_segments, list)
            assert isinstance(pd.affected_users, int)
            assert isinstance(pd.recommendation, str)
            assert len(pd.recommendation) > 0
            print(
                f"  {plat_name}: decision={pd.decision}, score={pd.score}, "
                f"halt={pd.should_halt_rollout}, segments={pd.affected_segments}"
            )

    def test_scenario_a_both_platforms_continue(self) -> None:
        """Scenario A: both platforms should be CONTINUE."""
        result = run_analysis("scenario_a")
        assert result.platform_decisions["android"].decision == Decision.CONTINUE
        assert result.platform_decisions["ios"].decision == Decision.CONTINUE
        assert result.decision == Decision.CONTINUE
        print(
            f"✓ Scenario A: android=CONTINUE({result.platform_decisions['android'].score}) "
            f"ios=CONTINUE({result.platform_decisions['ios'].score})"
        )

    def test_scenario_b_both_pause(self) -> None:
        """Scenario B: both platforms should show PAUSE-level issues."""
        result = run_analysis("scenario_b")
        assert result.platform_decisions["android"].decision == Decision.PAUSE
        assert result.platform_decisions["ios"].decision == Decision.PAUSE
        assert result.decision == Decision.PAUSE
        print(
            f"✓ Scenario B: android=PAUSE({result.platform_decisions['android'].score}) "
            f"ios=PAUSE({result.platform_decisions['ios'].score})"
        )

    def test_scenario_c_both_severe(self) -> None:
        """Scenario C: both platforms should show STOP-level issues."""
        result = run_analysis("scenario_c")
        android = result.platform_decisions["android"]
        ios = result.platform_decisions["ios"]
        assert android.decision == Decision.STOP, (
            f"Scenario C Android should be STOP, got {android.decision} (score={android.score})"
        )
        assert ios.decision == Decision.STOP, (
            f"Scenario C iOS should be STOP, got {ios.decision} (score={ios.score})"
        )
        assert result.decision == Decision.STOP
        print(
            f"✓ Scenario C: android=STOP({android.score}) ios=STOP({ios.score})"
        )

    def test_scenario_d_android_stop_ios_continue(self) -> None:
        """CRITICAL TEST: Scenario D — Android STOP but iOS CONTINUE."""
        result = run_analysis("scenario_d")
        android = result.platform_decisions["android"]
        ios = result.platform_decisions["ios"]
        assert android.decision == Decision.STOP, (
            f"Scenario D Android should be STOP, got {android.decision} (score={android.score})"
        )
        assert android.score >= 60, (
            f"Scenario D Android score should be >= 60, got {android.score}"
        )
        assert ios.decision == Decision.CONTINUE, (
            f"Scenario D iOS should be CONTINUE, got {ios.decision} (score={ios.score})"
        )
        assert ios.score < 30, (
            f"Scenario D iOS score should be < 30, got {ios.score}"
        )
        assert result.decision == Decision.STOP  # overall = worst
        print(
            f"✓ Scenario D: android=STOP({android.score}) ios=CONTINUE({ios.score})"
        )

    def test_scenario_e_android_continue_ios_pause(self) -> None:
        """CRITICAL TEST: Scenario E — Android CONTINUE but iOS PAUSE."""
        result = run_analysis("scenario_e")
        android = result.platform_decisions["android"]
        ios = result.platform_decisions["ios"]
        assert android.decision == Decision.CONTINUE, (
            f"Scenario E Android should be CONTINUE, got {android.decision} (score={android.score})"
        )
        assert android.score < 30, (
            f"Scenario E Android score should be < 30, got {android.score}"
        )
        assert ios.decision == Decision.PAUSE, (
            f"Scenario E iOS should be PAUSE, got {ios.decision} (score={ios.score})"
        )
        assert 30 <= ios.score < 60, (
            f"Scenario E iOS score should be 30-59, got {ios.score}"
        )
        assert result.decision == Decision.PAUSE  # overall = worst
        print(
            f"✓ Scenario E: android=CONTINUE({android.score}) ios=PAUSE({ios.score})"
        )

    def test_overall_decision_is_worst_case(self) -> None:
        """Overall decision should match the worst platform decision."""
        priority = {Decision.CONTINUE: 0, Decision.PAUSE: 1, Decision.STOP: 2}
        for scenario in ["scenario_a", "scenario_b", "scenario_c", "scenario_d", "scenario_e"]:
            result = run_analysis(scenario)
            plat_decisions = [pd.decision for pd in result.platform_decisions.values()]
            worst = max(plat_decisions, key=lambda d: priority[d])
            assert result.decision == worst, (
                f"{scenario}: overall={result.decision} but worst platform={worst}"
            )

    def test_summary_includes_platform_decisions(self) -> None:
        """get_summary should include platform_decisions."""
        summary = get_summary("scenario_d")
        assert "platform_decisions" in summary
        assert "android" in summary["platform_decisions"]
        assert "ios" in summary["platform_decisions"]
        # Check serialized structure
        android = summary["platform_decisions"]["android"]
        assert "decision" in android
        assert "score" in android
        assert "should_halt_rollout" in android
        assert "recommendation" in android

    def test_five_scenarios_available(self) -> None:
        """5 scenarios should be listed."""
        scenarios = get_available_scenarios()
        assert len(scenarios) == 5
        names = [s["name"] for s in scenarios]
        assert "scenario_a" in names
        assert "scenario_b" in names
        assert "scenario_c" in names
        assert "scenario_d" in names
        assert "scenario_e" in names

    def test_all_english(self) -> None:
        """Fallback explanations should not contain Turkish words."""
        turkish_words = [
            "Karar", "Tespit", "Oneri", "Aksiyon", "Degerlendirme",
            "Sorunlar", "durdurulmali", "devam", "etkilenen", "Sinyaller",
            "geri alinmali", "rollout analizi tamamlandi",
        ]
        from src.ai.report_generator import ReportGenerator
        gen = ReportGenerator()
        for scenario in ["scenario_a", "scenario_d", "scenario_e"]:
            report = gen.generate_full_report(scenario)
            for word in turkish_words:
                assert word not in report["explanation"], (
                    f"Turkish word '{word}' found in {scenario} explanation"
                )
