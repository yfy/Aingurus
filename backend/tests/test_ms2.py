"""MS-2 Test Suite: Adapter'lar, Orchestrator, Correlation Engine, Drift Detector.

Calistirma:
    cd backend
    python -m pytest tests/test_ms2.py -v
"""

import pytest

from src.adapters.firebase_adapter import FirebaseAdapter
from src.adapters.instana_adapter import InstanaAdapter
from src.adapters.dataroid_adapter import DataroidAdapter
from src.adapters.log_adapter import LogAdapter
from src.adapters.orchestrator import DataOrchestrator
from src.engine.correlation_engine import CorrelationEngine
from src.engine.drift_detector import DriftDetector
from src.models.enums import Platform, Source, Severity


# =============================================================================
# ADAPTER TESTLERI
# =============================================================================


class TestAdapters:
    """Adapter yukle, filtrele ve version comparison testleri."""

    def setup_method(self) -> None:
        """Her test oncesi orchestrator'i kur."""
        self.orch = DataOrchestrator()

    def test_load_scenario_a(self) -> None:
        """Senaryo A yuklenebiliyor mu?"""
        self.orch.load_scenario("scenario_a")
        metrics = self.orch.get_all_metrics()
        assert len(metrics) > 0
        # 4 kaynak var mi?
        sources = set(m.source for m in metrics)
        assert Source.FIREBASE in sources
        assert Source.INSTANA in sources
        assert Source.DATAROID in sources
        assert Source.LOGS in sources

    def test_load_scenario_b(self) -> None:
        """Senaryo B yuklenebiliyor mu?"""
        self.orch.load_scenario("scenario_b")
        metrics = self.orch.get_all_metrics()
        assert len(metrics) > 0

    def test_platform_filter(self) -> None:
        """Platform filtresi calisiyor mu?"""
        self.orch.load_scenario("scenario_a")
        android = self.orch.get_by_platform(Platform.ANDROID)
        ios = self.orch.get_by_platform(Platform.IOS)
        assert len(android) > 0
        assert len(ios) > 0
        assert all(m.platform == Platform.ANDROID for m in android)
        assert all(m.platform == Platform.IOS for m in ios)

    def test_version_comparison(self) -> None:
        """Version karsilastirma calisiyor mu?"""
        self.orch.load_scenario("scenario_a")
        comparisons = self.orch.get_version_comparison_all()
        assert len(comparisons) > 0
        # Her comparison'da gerekli alanlar var mi?
        for comp in comparisons:
            assert "old_avg" in comp
            assert "new_avg" in comp
            assert "pct_change" in comp

    def test_firebase_adapter_platform_filter(self) -> None:
        """Firebase adapter platform filtresi calisiyor mu?"""
        self.orch.load_scenario("scenario_a")
        android = self.orch.firebase.get_by_platform(Platform.ANDROID)
        ios = self.orch.firebase.get_by_platform(Platform.IOS)
        assert len(android) > 0
        assert len(ios) > 0
        # Android'de anr_rate olmali, iOS'ta hang_rate olmali
        android_metrics = set(m.metric_name for m in android)
        ios_metrics = set(m.metric_name for m in ios)
        assert "anr_rate" in android_metrics
        assert "hang_rate" in ios_metrics
        assert "anr_rate" not in ios_metrics
        assert "hang_rate" not in android_metrics

    def test_firebase_device_breakdown(self) -> None:
        """Firebase device breakdown calisiyor mu?"""
        self.orch.load_scenario("scenario_b")
        versions = self.orch.get_versions()
        breakdown = self.orch.firebase.get_device_breakdown(
            versions["new"], "startup_time"
        )
        assert "Samsung Galaxy A14" in breakdown
        # Senaryo B'de A14 startup_time yuksek olmali
        assert breakdown["Samsung Galaxy A14"] > 2500

    def test_instana_endpoint_filter(self) -> None:
        """Instana endpoint filtresi calisiyor mu?"""
        self.orch.load_scenario("scenario_a")
        auth = self.orch.instana.get_by_endpoint("auth_service")
        transfer = self.orch.instana.get_by_endpoint("transfer_service")
        assert len(auth) > 0
        assert len(transfer) > 0
        assert all("auth_service" in m.metric_name for m in auth)
        assert all("transfer_service" in m.metric_name for m in transfer)

    def test_instana_all_device_model_is_all(self) -> None:
        """Instana'da tum device_model degerlerinin 'all' olmasi gerekir."""
        self.orch.load_scenario("scenario_a")
        for m in self.orch.instana.get_all():
            assert m.device_model == "all"

    def test_dataroid_device_specific(self) -> None:
        """Dataroid'de cihaz bazli veri olmali."""
        self.orch.load_scenario("scenario_a")
        devices = set(m.device_model for m in self.orch.dataroid.get_all())
        assert "all" not in devices
        assert len(devices) == 6  # 6 farkli cihaz

    def test_log_adapter_metrics(self) -> None:
        """Log adapter metrikleri dogru yukleniyor mu?"""
        self.orch.load_scenario("scenario_a")
        metrics = set(m.metric_name for m in self.orch.logs.get_all())
        assert "domain_error_count" in metrics

    def test_source_filter(self) -> None:
        """get_by_source calisiyor mu?"""
        self.orch.load_scenario("scenario_a")
        firebase = self.orch.get_by_source(Source.FIREBASE)
        assert len(firebase) > 0
        assert all(m.source == Source.FIREBASE for m in firebase)

    def test_scenario_info(self) -> None:
        """Senaryo bilgisi dogru donuyor mu?"""
        self.orch.load_scenario("scenario_a")
        info = self.orch.get_scenario_info()
        assert info["scenario_name"] == "scenario_a"
        assert info["expected_decision"] == "CONTINUE"

    def test_versions(self) -> None:
        """Versiyon bilgisi dogru donuyor mu?"""
        self.orch.load_scenario("scenario_a")
        versions = self.orch.get_versions()
        assert versions["old"] == "12.3.1"
        assert versions["new"] == "12.3.2"


# =============================================================================
# CORRELATION TESTLERI
# =============================================================================


class TestCorrelation:
    """Correlation Engine testleri."""

    def test_scenario_a_no_major_signals(self) -> None:
        """Senaryo A'da buyuk anomali olmamali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_a")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        critical = [c for c in changes if c.severity == Severity.CRITICAL]
        assert len(critical) == 0, (
            f"Senaryo A'da CRITICAL sinyal olmamali: {critical}"
        )

    def test_scenario_a_no_correlations(self) -> None:
        """Senaryo A'da korelasyon olmamali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_a")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        correlations = engine.find_correlations(changes)
        assert len(correlations) == 0, (
            "Senaryo A'da korelasyon olmamali"
        )

    def test_scenario_b_has_correlations(self) -> None:
        """Senaryo B'de korelasyon bulunmali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_b")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        correlations = engine.find_correlations(changes)
        assert len(correlations) > 0, (
            "Senaryo B'de en az 1 korelasyon olmali"
        )

    def test_scenario_c_multi_source_correlation(self) -> None:
        """Senaryo C'de coklu kaynak korelasyonu olmali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_c")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        correlations = engine.find_correlations(changes)
        source_count = engine.get_correlated_source_count(correlations)
        assert source_count >= 2, (
            f"Senaryo C'de en az 2 korele kaynak olmali, "
            f"bulundu: {source_count}"
        )

    def test_correlation_cross_source_only(self) -> None:
        """Korelasyonlar sadece farkli kaynaklar arasinda olmali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_c")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        correlations = engine.find_correlations(changes)
        for corr in correlations:
            assert corr.source_a != corr.source_b, (
                f"Ayni kaynak korelasyonu: {corr.source_a}"
            )

    def test_correlation_score_bounded(self) -> None:
        """Korelasyon skorlari 0-1 arasinda olmali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_c")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        correlations = engine.find_correlations(changes)
        for corr in correlations:
            assert 0.0 <= corr.correlation_score <= 1.0, (
                f"Skor sinir disi: {corr.correlation_score}"
            )

    def test_scenario_c_platform_overlap(self) -> None:
        """Senaryo C'de platform overlap olmali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_c")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        assert engine.detect_platform_overlap(changes), (
            "Senaryo C'de en az 1 metrik her iki platformda anomali gostermeli"
        )

    def test_scenario_c_affected_segments(self) -> None:
        """Senaryo C'de etkilenen segmentler olmali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_c")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        segments = engine.get_affected_segments(changes)
        assert len(segments) > 0, (
            "Senaryo C'de etkilenen segment olmali"
        )

    def test_scenario_b_signal_changes_count(self) -> None:
        """Senaryo B'de makul sayida sinyal degisimi olmali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_b")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        # Firebase(24) + Instana(8) + Dataroid(12) + Logs(8) = 52
        assert len(changes) > 40, (
            f"Beklenen ~52 sinyal degisimi, bulundu: {len(changes)}"
        )

    def test_scenario_d_correlation_count_reasonable(self) -> None:
        """Scenario D correlations should be reasonable after dedup."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_d")
        engine = CorrelationEngine(orch)
        changes = engine.compute_signal_changes()
        correlations = engine.find_correlations(changes)
        # After dedup + top-N per source, should be much less than original 228
        assert len(correlations) <= 30, (
            f"After dedup, correlation count should be <= 30, found: {len(correlations)}"
        )
        assert len(correlations) > 0, (
            "Scenario D should have at least 1 cross-source correlation"
        )

    def test_correlations_all_cross_source_after_dedup(self) -> None:
        """All correlations must still be cross-source after dedup."""
        for scenario in ["scenario_b", "scenario_c", "scenario_d", "scenario_e"]:
            orch = DataOrchestrator()
            orch.load_scenario(scenario)
            engine = CorrelationEngine(orch)
            changes = engine.compute_signal_changes()
            correlations = engine.find_correlations(changes)
            for corr in correlations:
                assert corr.source_a != corr.source_b, (
                    f"{scenario}: Same-source correlation found: "
                    f"{corr.source_a} == {corr.source_b}"
                )


# =============================================================================
# DRIFT TESTLERI
# =============================================================================


class TestDriftDetector:
    """Drift Detector testleri."""

    def test_scenario_b_cohort_drift(self) -> None:
        """Senaryo B'de Samsung A14 segmentinde drift tespit edilmeli."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_b")
        detector = DriftDetector()

        new_version = orch.get_versions()["new"]
        firebase_metrics = orch.get_by_source(Source.FIREBASE)
        new_metrics = [
            m for m in firebase_metrics if m.app_version == new_version
        ]

        drifts = detector.detect_cohort_drift(
            new_metrics, "startup_time", new_version
        )
        drift_devices = [d["device_model"] for d in drifts if d["is_drift"]]
        assert "Samsung Galaxy A14" in drift_devices, (
            f"Samsung A14 drift tespit edilmeli. Bulunan: {drift_devices}"
        )

    def test_scenario_b_iphone_se_drift(self) -> None:
        """Senaryo B'de iPhone SE segmentinde drift tespit edilmeli."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_b")
        detector = DriftDetector()

        new_version = orch.get_versions()["new"]
        firebase_metrics = orch.get_by_source(Source.FIREBASE)
        new_metrics = [
            m for m in firebase_metrics if m.app_version == new_version
        ]

        drifts = detector.detect_cohort_drift(
            new_metrics, "launch_time", new_version
        )
        drift_devices = [d["device_model"] for d in drifts if d["is_drift"]]
        assert "iPhone SE" in drift_devices, (
            f"iPhone SE drift tespit edilmeli. Bulunan: {drift_devices}"
        )

    def test_scenario_a_no_drift(self) -> None:
        """Senaryo A'da drift olmamali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_a")
        detector = DriftDetector()

        new_version = orch.get_versions()["new"]
        all_metrics = orch.get_all_metrics()
        new_metrics = [
            m for m in all_metrics if m.app_version == new_version
        ]

        drifts = detector.analyze_all_cohorts(new_metrics, new_version)
        assert len(drifts) == 0, (
            f"Senaryo A'da drift olmamali. Bulunan: {drifts}"
        )

    def test_detect_anomaly_basic(self) -> None:
        """Temel anomali tespiti calisiyor mu?"""
        detector = DriftDetector()

        # Normal durum: benzer degerler
        result = detector.detect_anomaly(
            [1.0, 1.1, 0.9, 1.05],
            [1.02, 1.08, 0.95, 1.0],
        )
        assert not result["is_anomaly"]

        # Anomali durumu: buyuk fark
        result = detector.detect_anomaly(
            [1.0, 1.0, 1.0, 1.0],
            [2.0, 2.0, 2.0, 2.0],
        )
        assert result["is_anomaly"]
        assert result["is_significant"]
        assert result["pct_change"] > 90

    def test_compute_severity(self) -> None:
        """Severity hesaplamalari dogru mu?"""
        detector = DriftDetector()

        # crash_rate artisi (lower is better)
        assert detector.compute_severity(60.0, "crash_rate") == Severity.CRITICAL
        assert detector.compute_severity(25.0, "crash_rate") == Severity.WARNING
        assert detector.compute_severity(5.0, "crash_rate") == Severity.NORMAL

        # funnel_completion dususu (higher is better)
        assert detector.compute_severity(-55.0, "funnel_completion") == Severity.CRITICAL
        assert detector.compute_severity(-20.0, "funnel_completion") == Severity.WARNING
        assert detector.compute_severity(-5.0, "funnel_completion") == Severity.NORMAL

        # funnel_completion artisi (iyi yon, severity olmamali)
        assert detector.compute_severity(30.0, "funnel_completion") == Severity.NORMAL

    def test_drift_detector_instana_excluded(self) -> None:
        """Instana verileri drift analizine dahil edilmemeli."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_b")
        detector = DriftDetector()

        new_version = orch.get_versions()["new"]
        instana_metrics = orch.get_by_source(Source.INSTANA)
        new_metrics = [
            m for m in instana_metrics if m.app_version == new_version
        ]

        # Instana'da tum device_model="all", drift analizi bos donmeli
        drifts = detector.detect_cohort_drift(
            new_metrics, "api_latency_auth_service", new_version
        )
        assert len(drifts) == 0, (
            "Instana (device_model=all) drift analizine dahil edilmemeli"
        )

    def test_analyze_all_cohorts_scenario_b(self) -> None:
        """Senaryo B'de analyze_all_cohorts drift bulmali."""
        orch = DataOrchestrator()
        orch.load_scenario("scenario_b")
        detector = DriftDetector()

        new_version = orch.get_versions()["new"]
        # Sadece Firebase metrikleri (cihaz bazli)
        firebase_metrics = orch.get_by_source(Source.FIREBASE)
        new_metrics = [
            m for m in firebase_metrics if m.app_version == new_version
        ]

        drifts = detector.analyze_all_cohorts(new_metrics, new_version)
        assert len(drifts) > 0, (
            "Senaryo B Firebase'de en az 1 drift olmali"
        )
        # Samsung A14 driftlerden birinde olmali
        drift_devices = [d["device_model"] for d in drifts]
        assert "Samsung Galaxy A14" in drift_devices
