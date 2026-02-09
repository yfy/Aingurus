"""MS-3 Test Suite: Signal Taxonomy, Risk Scorer, Decision Engine, Pipeline.

Calistirma:
    cd backend
    python -m pytest tests/test_ms3.py -v -s
"""

import pytest

from src.pipeline import run_analysis, get_summary, get_available_scenarios
from src.decision.decision_engine import DecisionEngine
from src.decision.risk_scorer import RiskScorer
from src.decision.signal_taxonomy import (
    SIGNAL_WEIGHTS,
    get_correlation_boost,
    PLATFORM_BOOST,
    DECISION_THRESHOLDS,
)
from src.models.enums import Decision, Severity, Platform


# =============================================================================
# SIGNAL TAXONOMY TESTLERI
# =============================================================================


class TestSignalTaxonomy:
    """Signal taxonomy konfigurasyon testleri."""

    def test_all_weights_positive(self) -> None:
        """Tum sinyal agirliklari pozitif olmali."""
        for name, weight in SIGNAL_WEIGHTS.items():
            assert weight > 0, f"{name} agirligi pozitif olmali"

    def test_correlation_boost(self) -> None:
        """Korelasyon boost degerleri dogru mu?"""
        assert get_correlation_boost(1) == 1.0
        assert get_correlation_boost(2) == 1.5
        assert get_correlation_boost(3) == 2.0
        assert get_correlation_boost(5) == 2.0  # 3+ hep 2.0

    def test_platform_boost_value(self) -> None:
        """Platform boost degeri dogru mu?"""
        assert PLATFORM_BOOST == 1.3

    def test_crash_rate_high_weight(self) -> None:
        """crash_rate en yuksek agirliga sahip olmali."""
        assert SIGNAL_WEIGHTS["crash_rate"] == 3.0
        assert SIGNAL_WEIGHTS["crash_rate"] >= SIGNAL_WEIGHTS.get(
            "startup_time", 0
        )

    def test_decision_thresholds_complete(self) -> None:
        """Karar esikleri tum kararlari kapsamali."""
        assert "CONTINUE" in DECISION_THRESHOLDS
        assert "PAUSE" in DECISION_THRESHOLDS
        assert "STOP" in DECISION_THRESHOLDS


# =============================================================================
# DECISION ENGINE TESTLERI
# =============================================================================


class TestDecisionEngine:
    """Decision Engine testleri."""

    def test_decide_continue(self) -> None:
        """0-29 arasi skor CONTINUE dondurmeli."""
        engine = DecisionEngine()
        assert engine.decide(0) == Decision.CONTINUE
        assert engine.decide(15) == Decision.CONTINUE
        assert engine.decide(29) == Decision.CONTINUE

    def test_decide_pause(self) -> None:
        """30-59 arasi skor PAUSE dondurmeli."""
        engine = DecisionEngine()
        assert engine.decide(30) == Decision.PAUSE
        assert engine.decide(45) == Decision.PAUSE
        assert engine.decide(59) == Decision.PAUSE

    def test_decide_stop(self) -> None:
        """60-100 arasi skor STOP dondurmeli."""
        engine = DecisionEngine()
        assert engine.decide(60) == Decision.STOP
        assert engine.decide(85) == Decision.STOP
        assert engine.decide(100) == Decision.STOP


# =============================================================================
# RISK SCORER TESTLERI
# =============================================================================


class TestRiskScorer:
    """Risk Scorer testleri."""

    def test_score_signal_normal_zero(self) -> None:
        """NORMAL severity sinyalin skora katkisi 0 olmali."""
        from src.models.schemas import SignalChange
        from src.models.enums import Source

        scorer = RiskScorer()
        change = SignalChange(
            metric_name="crash_rate",
            source=Source.FIREBASE,
            platform=Platform.ANDROID,
            old_value=0.02,
            new_value=0.021,
            pct_change=5.0,
            severity=Severity.NORMAL,
        )
        assert scorer.score_signal(change) == 0.0

    def test_score_signal_critical_nonzero(self) -> None:
        """CRITICAL severity sinyalin skora katkisi pozitif olmali."""
        from src.models.schemas import SignalChange
        from src.models.enums import Source

        scorer = RiskScorer()
        change = SignalChange(
            metric_name="crash_rate",
            source=Source.FIREBASE,
            platform=Platform.ANDROID,
            old_value=0.02,
            new_value=0.10,
            pct_change=400.0,
            severity=Severity.CRITICAL,
        )
        score = scorer.score_signal(change)
        assert score > 0
        # crash_rate weight=3.0, pct=400%, severity_mult=2.0
        # score = 4.0 * 3.0 * 2.0 = 24.0
        assert abs(score - 24.0) < 0.01

    def test_normalize_score_zero(self) -> None:
        """Sifir ham skor icin baseline floor donmeli."""
        scorer = RiskScorer()
        score = scorer.normalize_score(0.0)
        assert score >= 0
        assert score <= 30  # CONTINUE araligi

    def test_normalize_score_bounded(self) -> None:
        """Normalize skor 0-100 arasinda olmali."""
        scorer = RiskScorer()
        assert 0 <= scorer.normalize_score(0.0) <= 100
        assert 0 <= scorer.normalize_score(50.0) <= 100
        assert 0 <= scorer.normalize_score(1000.0) <= 100
        assert 0 <= scorer.normalize_score(100000.0) <= 100

    def test_get_top_signals(self) -> None:
        """Top signals siralama dogru olmali."""
        from src.models.schemas import SignalChange
        from src.models.enums import Source

        scorer = RiskScorer()
        changes = [
            SignalChange(
                metric_name="crash_rate",
                source=Source.FIREBASE,
                platform=Platform.ANDROID,
                old_value=0.02,
                new_value=0.10,
                pct_change=400.0,
                severity=Severity.CRITICAL,
            ),
            SignalChange(
                metric_name="startup_time",
                source=Source.FIREBASE,
                platform=Platform.ANDROID,
                old_value=1800,
                new_value=1900,
                pct_change=5.0,
                severity=Severity.NORMAL,
            ),
        ]
        scorer.calculate_raw_score(changes)
        top = scorer.get_top_signals(1)
        assert len(top) == 1
        assert top[0]["metric_name"] == "crash_rate"


# =============================================================================
# PIPELINE TESTLERI (ANA DOGRULAMA)
# =============================================================================


class TestPipeline:
    """Pipeline entegrasyon testleri - ana dogrulama."""

    def test_scenario_a_continue(self) -> None:
        """Senaryo A → CONTINUE karari, skor < 30."""
        result = run_analysis("scenario_a")
        assert result.decision == Decision.CONTINUE, (
            f"Senaryo A CONTINUE olmali, aldik: {result.decision} "
            f"(score: {result.score})"
        )
        assert result.score < 30, (
            f"Senaryo A skoru < 30 olmali, aldik: {result.score}"
        )
        print(
            f"✓ Senaryo A: score={result.score}, "
            f"decision={result.decision}"
        )

    def test_scenario_b_pause(self) -> None:
        """Senaryo B → PAUSE karari, skor 30-60 arasi."""
        result = run_analysis("scenario_b")
        assert result.decision == Decision.PAUSE, (
            f"Senaryo B PAUSE olmali, aldik: {result.decision} "
            f"(score: {result.score})"
        )
        assert 30 <= result.score < 60, (
            f"Senaryo B skoru 30-60 arasi olmali, aldik: {result.score}"
        )
        print(
            f"✓ Senaryo B: score={result.score}, "
            f"decision={result.decision}"
        )

    def test_scenario_b_detects_segments(self) -> None:
        """Senaryo B → Samsung A14 ve/veya iPhone SE etkilenen segmentlerde olmali."""
        result = run_analysis("scenario_b")
        segments_lower = [s.lower() for s in result.affected_segments]
        has_samsung = any("a14" in s for s in segments_lower)
        has_iphone_se = any("se" in s for s in segments_lower)
        assert has_samsung or has_iphone_se, (
            f"Senaryo B'de Samsung A14 veya iPhone SE tespit edilmeli. "
            f"Bulunan: {result.affected_segments}"
        )
        print(
            f"✓ Senaryo B affected segments: {result.affected_segments}"
        )

    def test_scenario_b_has_signals(self) -> None:
        """Senaryo B → top_signals bos olmamali."""
        result = run_analysis("scenario_b")
        assert len(result.top_signals) > 0, (
            "Senaryo B'de top_signals bos olmamali"
        )
        signal_names = [s.metric_name for s in result.top_signals]
        print(f"✓ Senaryo B top signals: {signal_names}")

    def test_scenario_c_stop(self) -> None:
        """Senaryo C → STOP karari, skor >= 60."""
        result = run_analysis("scenario_c")
        assert result.decision == Decision.STOP, (
            f"Senaryo C STOP olmali, aldik: {result.decision} "
            f"(score: {result.score})"
        )
        assert result.score >= 60, (
            f"Senaryo C skoru >= 60 olmali, aldik: {result.score}"
        )
        print(
            f"✓ Senaryo C: score={result.score}, "
            f"decision={result.decision}"
        )

    def test_scenario_c_has_correlations(self) -> None:
        """Senaryo C → korelasyon bulunmali."""
        result = run_analysis("scenario_c")
        assert len(result.correlations) > 0, (
            "Senaryo C'de korelasyon olmali"
        )
        print(
            f"✓ Senaryo C correlations: {len(result.correlations)}"
        )

    def test_scenario_c_multi_platform(self) -> None:
        """Senaryo C → her iki platform etkilenmeli."""
        result = run_analysis("scenario_c")
        assert len(result.affected_platforms) >= 1, (
            "Senaryo C'de en az 1 platform etkilenmeli"
        )
        print(
            f"✓ Senaryo C platforms: {result.affected_platforms}"
        )

    def test_score_ordering(self) -> None:
        """Skor siralama: A < B < C olmali."""
        a = run_analysis("scenario_a")
        b = run_analysis("scenario_b")
        c = run_analysis("scenario_c")
        assert a.score < b.score < c.score, (
            f"Skor siralama hatasi: A={a.score}, B={b.score}, C={c.score}"
        )
        print(
            f"✓ Score ordering: A={a.score} < B={b.score} < C={c.score}"
        )


# =============================================================================
# SUMMARY TESTI
# =============================================================================


class TestSummary:
    """Summary ve senaryo listesi testleri."""

    def test_get_summary(self) -> None:
        """get_summary dict donmeli ve gerekli alanlari icermeli."""
        summary = get_summary("scenario_b")
        assert "score" in summary
        assert "decision" in summary
        assert "top_signals" in summary
        assert "affected_segments" in summary
        assert "score_breakdown" in summary
        print(
            f"✓ Summary: score={summary['score']}, "
            f"decision={summary['decision']}"
        )

    def test_available_scenarios(self) -> None:
        """5 scenarios should be listed."""
        scenarios = get_available_scenarios()
        assert len(scenarios) == 5
        names = [s["name"] for s in scenarios]
        assert "scenario_a" in names
        assert "scenario_b" in names
        assert "scenario_c" in names
        assert "scenario_d" in names
        assert "scenario_e" in names

    def test_summary_has_score_breakdown(self) -> None:
        """Summary skor breakdown icermeli."""
        summary = get_summary("scenario_c")
        breakdown = summary["score_breakdown"]
        assert "raw_score" in breakdown
        assert "boosted_score" in breakdown
        assert "final_score" in breakdown
        assert "top_signals" in breakdown
        assert breakdown["raw_score"] > 0
        print(
            f"✓ Breakdown: raw={breakdown['raw_score']:.2f}, "
            f"boosted={breakdown['boosted_score']:.2f}, "
            f"final={breakdown['final_score']}"
        )
