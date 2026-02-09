"""Servis log verilerini normalize eden adapter.

Log kaynaklarindan gelen domain_error_count ve error_signature
metriklerini yukler ve filtreleme metodlari saglar.
"""

from __future__ import annotations

from ..models.enums import Platform, Source
from ..models.schemas import NormalizedMetric


class LogAdapter:
    """Servis log verilerini normalize eder.

    Log metrikleri platform-agnostic olup her platform icin
    ayri data point icerir. Tum kayitlarda device_model='all'.
    """

    def __init__(self) -> None:
        """Bos adapter olustur."""
        self.metrics: list[NormalizedMetric] = []

    def load_from_scenario(self, scenario_data: dict) -> None:
        """Senaryo JSON'indaki 'logs' verisini yukler.

        scenario_data["data"]["logs"] listesindeki her dict'i
        NormalizedMetric'e parse eder.

        Args:
            scenario_data: Tam senaryo JSON verisi.
        """
        raw_list = scenario_data.get("data", {}).get("logs", [])
        self.metrics = [NormalizedMetric(**record) for record in raw_list]

    def get_all(self) -> list[NormalizedMetric]:
        """Tum log metriklerini dondur.

        Returns:
            Log kaynagindan yuklenen tum NormalizedMetric listesi.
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

    def get_metric(self, metric_name: str) -> list[NormalizedMetric]:
        """Belirli metrik adina gore filtrele.

        Args:
            metric_name: Metrik adi (ornegin 'domain_error_count').

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if m.metric_name == metric_name]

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
