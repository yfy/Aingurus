"""Instana APM backend telemetri verilerini normalize eden adapter.

Instana'dan gelen api_latency, error_rate ve dependency_health
metriklerini yukler ve filtreleme metodlari saglar.
"""

from __future__ import annotations

from ..models.enums import Platform, Source
from ..models.schemas import NormalizedMetric


class InstanaAdapter:
    """Instana APM backend telemetri verilerini normalize eder.

    Backend servis metrikleri platform-agnostic olup her platform icin
    ayri data point icerir. Tum kayitlarda device_model='all'.
    """

    def __init__(self) -> None:
        """Bos adapter olustur."""
        self.metrics: list[NormalizedMetric] = []

    def load_from_scenario(self, scenario_data: dict) -> None:
        """Senaryo JSON'indaki 'instana' verisini yukler.

        scenario_data["data"]["instana"] listesindeki her dict'i
        NormalizedMetric'e parse eder.

        Args:
            scenario_data: Tam senaryo JSON verisi.
        """
        raw_list = scenario_data.get("data", {}).get("instana", [])
        self.metrics = [NormalizedMetric(**record) for record in raw_list]

    def get_all(self) -> list[NormalizedMetric]:
        """Tum instana metriklerini dondur.

        Returns:
            Instana kaynagindan yuklenen tum NormalizedMetric listesi.
        """
        return list(self.metrics)

    def get_by_version(self, version: str) -> list[NormalizedMetric]:
        """Belirli app_version'a ait metrikleri filtrele.

        Args:
            version: Uygulama versiyonu.

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if m.app_version == version]

    def get_by_platform(self, platform: Platform) -> list[NormalizedMetric]:
        """Platform filtresi.

        Args:
            platform: Platform enum degeri.

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if m.platform == platform]

    def get_metric(self, metric_name: str) -> list[NormalizedMetric]:
        """Belirli metrik adina gore filtrele.

        Args:
            metric_name: Metrik adi (ornegin 'api_latency_auth_service').

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if m.metric_name == metric_name]

    def get_by_endpoint(self, endpoint: str) -> list[NormalizedMetric]:
        """Belirli endpoint'e gore filtrele.

        Instana metric_name'lerinde endpoint bilgisi bulunur
        (ornegin 'api_latency_auth_service'). Bu metod metric_name
        icinde endpoint string'ini arar.

        Args:
            endpoint: Endpoint adi (ornegin 'auth_service' veya 'transfer_service').

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if endpoint in m.metric_name]

    def get_version_comparison(
        self, old_version: str, new_version: str, metric_name: str
    ) -> dict:
        """Iki versiyon arasinda belirli bir metrigin ortalamasini karsilastir.

        Args:
            old_version: Eski versiyon.
            new_version: Yeni versiyon.
            metric_name: Karsilastirilacak metrik adi.

        Returns:
            {'old_avg': float, 'new_avg': float, 'pct_change': float}
        """
        old_values = [
            m.metric_value
            for m in self.metrics
            if m.app_version == old_version and m.metric_name == metric_name
        ]
        new_values = [
            m.metric_value
            for m in self.metrics
            if m.app_version == new_version and m.metric_name == metric_name
        ]

        old_avg = sum(old_values) / len(old_values) if old_values else 0.0
        new_avg = sum(new_values) / len(new_values) if new_values else 0.0

        if old_avg == 0.0:
            pct_change = 0.0
        else:
            pct_change = ((new_avg - old_avg) / old_avg) * 100.0

        return {
            "old_avg": round(old_avg, 6),
            "new_avg": round(new_avg, 6),
            "pct_change": round(pct_change, 2),
        }
