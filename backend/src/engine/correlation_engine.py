"""Sinyal korelasyon motoru.

Farkli kaynaklardan gelen sinyalleri analiz ederek version-over-version
degisimleri hesaplar ve cross-source korelasyonlari tespit eder.
"""

from __future__ import annotations

from ..models.schemas import NormalizedMetric, SignalChange, CorrelationResult
from ..models.enums import Platform, Source, Severity, MetricType
from ..adapters.orchestrator import DataOrchestrator


# Artis = bozulma olan metrikler (dusuk olmasi iyi)
LOWER_IS_BETTER: set[str] = {
    "crash_rate",
    "anr_rate",
    "hang_rate",
    "error_rate",
    "domain_error_count",
    "error_signature_SGK_QUERY_TIMEOUT",
    "error_signature_AUTH_TOKEN_EXPIRED",
    "error_signature_TRANSFER_VALIDATION_FAIL",
    "startup_time",
    "launch_time",
    "screen_render_time",
    "api_latency_auth_service",
    "api_latency_transfer_service",
}

# Dusus = bozulma olan metrikler (yuksek olmasi iyi)
HIGHER_IS_BETTER: set[str] = {
    "funnel_completion",
    "dependency_health",
    "session_duration",
}


def _is_degrading(signal: SignalChange) -> bool:
    """Sinyalin bozulma yonunde olup olmadigini kontrol et.

    Args:
        signal: Kontrol edilecek sinyal degisimi.

    Returns:
        True eger sinyal bozulma gosteriyorsa.
    """
    if signal.metric_name in LOWER_IS_BETTER:
        return signal.pct_change > 0
    elif signal.metric_name in HIGHER_IS_BETTER:
        return signal.pct_change < 0
    # Bilinmeyen metrik: herhangi bir degisimi potansiyel bozulma say
    return abs(signal.pct_change) > 0


def _classify_severity(pct_change: float) -> Severity:
    """Yuzde degisime gore severity siniflandir.

    Args:
        pct_change: Yuzde degisim degeri.

    Returns:
        Severity enum degeri.
    """
    abs_change = abs(pct_change)
    if abs_change >= 50.0:
        return Severity.CRITICAL
    elif abs_change >= 15.0:
        return Severity.WARNING
    return Severity.NORMAL


class CorrelationEngine:
    """Farkli kaynaklardan gelen sinyalleri korelasyonlar.

    Kullanim:
        engine = CorrelationEngine(orchestrator)
        changes = engine.compute_signal_changes()
        correlations = engine.find_correlations(changes)
    """

    def __init__(self, orchestrator: DataOrchestrator) -> None:
        """Korelasyon motorunu olustur.

        Args:
            orchestrator: Veri orkestratoru.
        """
        self.orchestrator = orchestrator

    def compute_signal_changes(self) -> list[SignalChange]:
        """Tum metriklerin version-over-version degisimlerini hesapla.

        1. orchestrator.get_version_comparison_all() cagir
        2. Her comparison icin SignalChange objesi olustur
        3. Severity belirle:
           - pct_change < 15% → NORMAL
           - 15% <= pct_change < 50% → WARNING
           - pct_change >= 50% → CRITICAL

        Returns:
            SignalChange listesi.
        """
        comparisons = self.orchestrator.get_version_comparison_all()
        changes: list[SignalChange] = []

        for comp in comparisons:
            pct_change = comp["pct_change"]
            severity = _classify_severity(pct_change)

            # Platform string'i Platform enum'a cevir
            platform = Platform(comp["platform"])
            source = Source(comp["source"])

            changes.append(
                SignalChange(
                    metric_name=comp["metric_name"],
                    source=source,
                    platform=platform,
                    old_value=comp["old_avg"],
                    new_value=comp["new_avg"],
                    pct_change=pct_change,
                    severity=severity,
                    segment=comp.get("device_model", "all"),
                )
            )

        return changes

    def find_correlations(
        self, changes: list[SignalChange]
    ) -> list[CorrelationResult]:
        """Farkli kaynaklardan gelen anomalileri korele et.

        Korelasyon kurallari:
        1. Sadece WARNING veya CRITICAL severity olanlari degerlendir
        2. Iki sinyal korele sayilir eger:
           a. Farkli source'tan geliyorlar
           b. Ayni yonde bozulma var (ikisi de kotulesmis)
           c. Ayni zaman penceresinde gerceklesmis
        3. correlation_score = min(abs(pct_a), abs(pct_b)) / 100, max 1.0
        4. affected_platforms: iki sinyalin platform'larinin birlesi

        Args:
            changes: SignalChange listesi.

        Returns:
            CorrelationResult listesi.
        """
        # Only WARNING/CRITICAL signals in the degrading direction
        significant = [
            s
            for s in changes
            if s.severity in (Severity.WARNING, Severity.CRITICAL)
            and _is_degrading(s)
        ]

        # Deduplicate signals before cross-source pairing to prevent
        # Cartesian explosion from device/platform variants.
        #
        # Platform-specific sources (Firebase, Dataroid):
        #   key = (source, metric_name, platform) — one repr per platform
        #   e.g. crash_rate on 3 Android devices → 1 representative signal
        #
        # Shared backend sources (Instana, Logs):
        #   key = (source, metric_name) — one repr regardless of platform
        #   because android/ios entries are nearly identical for backend metrics
        _SHARED_SOURCES = {Source.INSTANA, Source.LOGS}
        dedup_map: dict[tuple, SignalChange] = {}
        for s in significant:
            if s.source in _SHARED_SOURCES:
                key = (s.source, s.metric_name)
            else:
                key = (s.source, s.metric_name, s.platform)
            if key not in dedup_map or abs(s.pct_change) > abs(dedup_map[key].pct_change):
                dedup_map[key] = s

        # Keep only top N signals per source (by severity then |pct_change|)
        # to prevent combinatorial explosion with many metrics
        _MAX_SIGNALS_PER_SOURCE = 2
        from collections import defaultdict as _defaultdict
        source_groups: dict[Source, list[SignalChange]] = _defaultdict(list)
        for s in dedup_map.values():
            source_groups[s.source].append(s)

        significant = []
        for source_signals in source_groups.values():
            source_signals.sort(
                key=lambda s: (
                    0 if s.severity == Severity.CRITICAL else 1,
                    -abs(s.pct_change),
                ),
            )
            significant.extend(source_signals[:_MAX_SIGNALS_PER_SOURCE])

        correlations: list[CorrelationResult] = []
        seen_pairs: set[tuple[str, str]] = set()

        for i, sig_a in enumerate(significant):
            for sig_b in significant[i + 1 :]:
                # Farkli kaynaklardan gelmeli
                if sig_a.source == sig_b.source:
                    continue

                # Tekrar onleme icin canonical pair key
                key_a = (
                    f"{sig_a.source.value}:{sig_a.metric_name}"
                    f":{sig_a.segment}:{sig_a.platform.value}"
                )
                key_b = (
                    f"{sig_b.source.value}:{sig_b.metric_name}"
                    f":{sig_b.segment}:{sig_b.platform.value}"
                )
                pair_key = (min(key_a, key_b), max(key_a, key_b))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                # Korelasyon skoru hesapla
                abs_a = abs(sig_a.pct_change)
                abs_b = abs(sig_b.pct_change)
                if max(abs_a, abs_b) == 0:
                    continue

                score = min(abs_a, abs_b) / 100.0
                score = min(score, 1.0)

                # Etkilenen platformlar
                platforms = list({sig_a.platform, sig_b.platform})

                correlations.append(
                    CorrelationResult(
                        signal_a=f"{sig_a.metric_name}:{sig_a.segment}",
                        signal_b=f"{sig_b.metric_name}:{sig_b.segment}",
                        source_a=sig_a.source,
                        source_b=sig_b.source,
                        correlation_score=round(score, 4),
                        time_window_minutes=15,
                        affected_platforms=platforms,
                    )
                )

        return correlations

    def get_correlated_source_count(
        self, correlations: list[CorrelationResult]
    ) -> int:
        """Korelasyona dahil olan benzersiz source sayisini dondur.

        Ornegin firebase-instana ve firebase-dataroid varsa
        → 3 benzersiz source.

        Args:
            correlations: CorrelationResult listesi.

        Returns:
            Benzersiz kaynak sayisi.
        """
        sources: set[Source] = set()
        for corr in correlations:
            sources.add(corr.source_a)
            sources.add(corr.source_b)
        return len(sources)

    def detect_platform_overlap(
        self, changes: list[SignalChange]
    ) -> bool:
        """Ayni anomalinin hem Android hem iOS'ta gorulup gorulmedigini kontrol et.

        Args:
            changes: SignalChange listesi.

        Returns:
            True eger en az 1 metrik her iki platformda da anomali gosteriyorsa.
        """
        # Anomali gosteren metrikleri topla (metrik adi bazinda)
        anomaly_metrics: dict[str, set[Platform]] = {}
        for change in changes:
            if change.severity in (Severity.WARNING, Severity.CRITICAL):
                anomaly_metrics.setdefault(change.metric_name, set()).add(
                    change.platform
                )

        # Her iki platformda da anomali gosterenler
        for metric_name, platforms in anomaly_metrics.items():
            if Platform.ANDROID in platforms and Platform.IOS in platforms:
                return True

        return False

    def get_affected_segments(
        self, changes: list[SignalChange]
    ) -> list[str]:
        """Anomali gosteren segment/device listesini dondur.

        Sadece NORMAL olmayan sinyallerin segment'lerini toplar.

        Args:
            changes: SignalChange listesi.

        Returns:
            Benzersiz segment listesi.
        """
        segments: set[str] = set()
        for change in changes:
            if change.severity != Severity.NORMAL:
                segments.add(change.segment)

        # "all" segmentini cikar (anlamli degil)
        segments.discard("all")
        return sorted(segments)
