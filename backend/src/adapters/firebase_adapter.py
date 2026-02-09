"""Firebase Analytics & Performance verilerini normalize eden adapter.

Firebase Crashlytics, Performance ve Analytics verilerini
NormalizedMetric formatina donusturur ve filtreleme metodlari saglar.
"""

from __future__ import annotations

from ..models.enums import Platform, Source
from ..models.schemas import NormalizedMetric


class FirebaseAdapter:
    """Firebase Analytics & Performance verilerini normalize eder.

    Firebase'den gelen crash_rate, anr_rate/hang_rate, startup_time/launch_time
    ve screen_render_time metriklerini yukler ve filtreler.
    """

    def __init__(self) -> None:
        """Bos adapter olustur."""
        self.metrics: list[NormalizedMetric] = []

    def load_from_scenario(self, scenario_data: dict) -> None:
        """Senaryo JSON'indaki 'firebase' verisini yukler.

        scenario_data["data"]["firebase"] listesindeki her dict'i
        NormalizedMetric'e parse eder.

        Args:
            scenario_data: Tam senaryo JSON verisi.
        """
        raw_list = scenario_data.get("data", {}).get("firebase", [])
        self.metrics = [NormalizedMetric(**record) for record in raw_list]

    def get_all(self) -> list[NormalizedMetric]:
        """Tum firebase metriklerini dondur.

        Returns:
            Firebase kaynagindan yuklenen tum NormalizedMetric listesi.
        """
        return list(self.metrics)

    def get_by_version(self, version: str) -> list[NormalizedMetric]:
        """Belirli app_version'a ait metrikleri filtrele.

        Args:
            version: Uygulama versiyonu (ornegin '12.3.1').

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if m.app_version == version]

    def get_by_platform(self, platform: Platform) -> list[NormalizedMetric]:
        """Android veya iOS filtresi.

        Args:
            platform: Platform enum degeri.

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if m.platform == platform]

    def get_by_device(self, device_model: str) -> list[NormalizedMetric]:
        """Belirli cihaz modeline gore filtrele.

        Args:
            device_model: Cihaz modeli (ornegin 'Samsung Galaxy S24').

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if m.device_model == device_model]

    def get_metric(self, metric_name: str) -> list[NormalizedMetric]:
        """Belirli metrik adina gore filtrele.

        Args:
            metric_name: Metrik adi (ornegin 'crash_rate', 'startup_time').

        Returns:
            Filtrelenmis metrik listesi.
        """
        return [m for m in self.metrics if m.metric_name == metric_name]

    def get_version_comparison(
        self, old_version: str, new_version: str, metric_name: str
    ) -> dict:
        """Iki versiyon arasinda belirli bir metrigin ortalamasini karsilastir.

        Args:
            old_version: Eski versiyon (ornegin '12.3.1').
            new_version: Yeni versiyon (ornegin '12.3.2').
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

    def get_device_breakdown(
        self, version: str, metric_name: str
    ) -> dict[str, float]:
        """Belirli versiyon ve metrik icin cihaz bazli ortalama.

        Args:
            version: Uygulama versiyonu.
            metric_name: Metrik adi.

        Returns:
            Cihaz modeli -> ortalama deger eslesmesi.
            Ornegin: {'Samsung Galaxy S24': 1850.0, 'Samsung Galaxy A14': 3200.0}
        """
        filtered = [
            m
            for m in self.metrics
            if m.app_version == version and m.metric_name == metric_name
        ]

        device_values: dict[str, list[float]] = {}
        for m in filtered:
            device_values.setdefault(m.device_model, []).append(m.metric_value)

        return {
            device: round(sum(values) / len(values), 4)
            for device, values in device_values.items()
            if values
        }
