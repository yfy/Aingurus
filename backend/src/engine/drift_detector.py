"""Cohort bazli anomali ve behavioral drift tespiti.

Genel metriklerin normal gorunurken belirli cihaz/segment
gruplarinda bozulma olup olmadigini tespit eder.
Bu modul ozellikle Senaryo B (silent degradation) tespiti icin kritiktir.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np
from scipy import stats

from ..models.schemas import NormalizedMetric, SignalChange
from ..models.enums import Platform, Severity


# Artis = bozulma olan metrikler
LOWER_IS_BETTER: set[str] = {
    "crash_rate",
    "anr_rate",
    "hang_rate",
    "error_rate",
    "domain_error_count",
    "startup_time",
    "launch_time",
    "screen_render_time",
    "api_latency_auth_service",
    "api_latency_transfer_service",
    "error_signature_SGK_QUERY_TIMEOUT",
    "error_signature_AUTH_TOKEN_EXPIRED",
    "error_signature_TRANSFER_VALIDATION_FAIL",
}

# Dusus = bozulma olan metrikler
HIGHER_IS_BETTER: set[str] = {
    "funnel_completion",
    "dependency_health",
    "session_duration",
}


class DriftDetector:
    """Cohort bazli anomali ve behavioral drift tespiti.

    Genel ortalama normal gorunurken belirli device_model segmentlerinde
    performans bozulmasi olup olmadigini tespit eder.

    Kullanim:
        detector = DriftDetector()
        result = detector.detect_anomaly(old_vals, new_vals)
        drifts = detector.detect_cohort_drift(metrics, 'startup_time', '12.3.2')
    """

    def __init__(self) -> None:
        """Drift detector olustur."""
        self.anomaly_threshold: float = 0.15  # %15 sapma = anomali

    def detect_anomaly(
        self, old_values: list[float], new_values: list[float]
    ) -> dict[str, Any]:
        """Iki deger serisi arasinda anomali var mi kontrol et.

        Mann-Whitney U testi kullanarak istatistiksel anlamlilik kontrol eder.

        Args:
            old_values: Eski versiyon deger serisi.
            new_values: Yeni versiyon deger serisi.

        Returns:
            {
                'old_mean': float,
                'new_mean': float,
                'pct_change': float,
                'is_anomaly': bool,
                'p_value': float,
                'is_significant': bool
            }
        """
        if not old_values or not new_values:
            return {
                "old_mean": 0.0,
                "new_mean": 0.0,
                "pct_change": 0.0,
                "is_anomaly": False,
                "p_value": 1.0,
                "is_significant": False,
            }

        old_mean = float(np.mean(old_values))
        new_mean = float(np.mean(new_values))

        if old_mean == 0.0:
            pct_change = 0.0
        else:
            pct_change = ((new_mean - old_mean) / old_mean) * 100.0

        is_anomaly = abs(pct_change / 100.0) > self.anomaly_threshold

        # Mann-Whitney U testi
        try:
            _, p_value = stats.mannwhitneyu(
                old_values, new_values, alternative="two-sided"
            )
            p_value = float(p_value)
        except ValueError:
            # Tum degerler ayni ise ValueError firlatir
            p_value = 1.0

        is_significant = p_value < 0.05

        return {
            "old_mean": round(old_mean, 6),
            "new_mean": round(new_mean, 6),
            "pct_change": round(pct_change, 2),
            "is_anomaly": is_anomaly,
            "p_value": round(p_value, 6),
            "is_significant": is_significant,
        }

    def detect_cohort_drift(
        self,
        metrics: list[NormalizedMetric],
        metric_name: str,
        version: str,
    ) -> list[dict[str, Any]]:
        """Genel ortalama normal gorunurken belirli segmentlerde bozulma var mi?

        1. Tum metrikleri device_model bazinda grupla
        2. Her device icin ortalama hesapla
        3. Genel ortalama ile karsilastir
        4. Genel ortalamadan %threshold kadar sapan cihazlari raporla

        Bu metod Senaryo B'nin tespiti icin kritiktir:
        Genel startup ortalamasi ~2100ms (normal gorunur) ama Samsung A14'te ~2900ms.

        Args:
            metrics: NormalizedMetric listesi.
            metric_name: Analiz edilecek metrik adi.
            version: Uygulama versiyonu.

        Returns:
            [
                {
                    'device_model': 'Samsung Galaxy A14',
                    'platform': 'android',
                    'metric_name': 'startup_time',
                    'device_avg': 3200.0,
                    'overall_avg': 2100.0,
                    'deviation_pct': 52.4,
                    'is_drift': True
                },
                ...
            ]
        """
        # Filtreleme: metrik adi, versiyon ve device_model != "all"
        filtered = [
            m
            for m in metrics
            if m.metric_name == metric_name
            and m.app_version == version
            and m.device_model != "all"
        ]

        if not filtered:
            return []

        # Device bazinda grupla
        device_groups: dict[str, list[NormalizedMetric]] = defaultdict(list)
        for m in filtered:
            device_groups[m.device_model].append(m)

        # En az 2 farkli cihaz olmali
        if len(device_groups) < 2:
            return []

        # Genel ortalama (tum cihazlar)
        all_values = [m.metric_value for m in filtered]
        overall_avg = float(np.mean(all_values))

        results: list[dict[str, Any]] = []

        for device_model, device_metrics in device_groups.items():
            device_values = [m.metric_value for m in device_metrics]
            device_avg = float(np.mean(device_values))

            # Platform bilgisini al (bir cihaz tek platformdadir)
            platform = device_metrics[0].platform.value

            # Sapmay hesapla
            if overall_avg != 0.0:
                deviation_pct = (
                    (device_avg - overall_avg) / overall_avg
                ) * 100.0
            else:
                deviation_pct = 0.0

            # Drift kontrolu: sapma threshold'u asiyorsa
            is_drift = abs(deviation_pct / 100.0) > self.anomaly_threshold

            results.append(
                {
                    "device_model": device_model,
                    "platform": platform,
                    "metric_name": metric_name,
                    "device_avg": round(device_avg, 4),
                    "overall_avg": round(overall_avg, 4),
                    "deviation_pct": round(deviation_pct, 2),
                    "is_drift": is_drift,
                }
            )

        # Mutlak sapma buyuklugune gore sirala (en buyuk sapma basta)
        results.sort(key=lambda x: abs(x["deviation_pct"]), reverse=True)
        return results

    def analyze_all_cohorts(
        self,
        metrics: list[NormalizedMetric],
        version: str,
    ) -> list[dict[str, Any]]:
        """Tum metrikler icin cohort drift analizi yap.

        1. metrics'teki benzersiz metric_name'leri bul
        2. Her biri icin detect_cohort_drift cagir
        3. Sadece is_drift=True olanlari topla ve dondur

        Args:
            metrics: NormalizedMetric listesi.
            version: Uygulama versiyonu.

        Returns:
            Drift tespit edilen sonuclarin listesi.
        """
        # device_model="all" olanlari haric tut
        device_specific = [m for m in metrics if m.device_model != "all"]

        # Benzersiz metrik adlarini bul
        metric_names = {m.metric_name for m in device_specific}

        all_drifts: list[dict[str, Any]] = []

        for metric_name in sorted(metric_names):
            drifts = self.detect_cohort_drift(metrics, metric_name, version)
            # Sadece is_drift=True olanlari ekle
            all_drifts.extend([d for d in drifts if d["is_drift"]])

        return all_drifts

    def compute_severity(
        self, pct_change: float, metric_name: str
    ) -> Severity:
        """Yuzde degisime gore severity belirle.

        Performans metrikleri (startup_time, api_latency, vb.):
          artis kotu → pozitif pct_change degerlendirilir

        Oran metrikleri (funnel_completion, dependency_health):
          dusus kotu → negatif pct_change degerlendirilir

        Error metrikleri (crash_rate, error_rate):
          artis kotu → pozitif pct_change degerlendirilir

        Esikler:
          abs(effective_change) < 15% → NORMAL
          15% <= abs(effective_change) < 50% → WARNING
          abs(effective_change) >= 50% → CRITICAL

        Args:
            pct_change: Yuzde degisim.
            metric_name: Metrik adi.

        Returns:
            Severity enum degeri.
        """
        # Efektif degisimi hesapla (bozulma yonunde)
        if metric_name in HIGHER_IS_BETTER:
            # Dusus kotu: negatif pct_change'i pozitif yap
            effective = abs(pct_change) if pct_change < 0 else 0.0
        elif metric_name in LOWER_IS_BETTER:
            # Artis kotu: pozitif pct_change'i kullan
            effective = abs(pct_change) if pct_change > 0 else 0.0
        else:
            # Bilinmeyen metrik: mutlak degeri kullan
            effective = abs(pct_change)

        if effective >= 50.0:
            return Severity.CRITICAL
        elif effective >= 15.0:
            return Severity.WARNING
        return Severity.NORMAL
