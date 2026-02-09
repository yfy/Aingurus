"""Tum adapter'lari yoneten ve senaryo verisini yukleyen orkestrator.

DataOrchestrator, Firebase, Instana, Dataroid ve Log adapter'larini
yonetir, mock data JSON dosyalarini okur ve birlestirmis veri erisimi saglar.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .firebase_adapter import FirebaseAdapter
from .instana_adapter import InstanaAdapter
from .dataroid_adapter import DataroidAdapter
from .log_adapter import LogAdapter
from ..models.schemas import NormalizedMetric
from ..models.enums import Platform, Source
from ..utils.config import config


# Cihaz bazli veri ureten kaynaklar (device_model spesifik)
DEVICE_SPECIFIC_SOURCES = {Source.FIREBASE, Source.DATAROID}

# Platform bazli veri ureten kaynaklar (device_model="all")
PLATFORM_ONLY_SOURCES = {Source.INSTANA, Source.LOGS}


class DataOrchestrator:
    """Tum adapter'lari yonetir, senaryo verisini yukler ve birlestirir.

    Kullanim:
        orch = DataOrchestrator()
        orch.load_scenario("scenario_b")
        metrics = orch.get_all_metrics()
    """

    def __init__(self) -> None:
        """Orkestrator ve tum adapter'lari olustur."""
        self.firebase = FirebaseAdapter()
        self.instana = InstanaAdapter()
        self.dataroid = DataroidAdapter()
        self.logs = LogAdapter()
        self.scenario_data: dict = {}

    def load_scenario(self, scenario_name: str) -> None:
        """Mock data JSON dosyasini yukle ve tum adapter'lara dagit.

        Dosya yolu: config.MOCK_DATA_DIR / f"{scenario_name}.json"

        1. JSON dosyasini oku
        2. self.scenario_data olarak sakla
        3. Her adapter'in load_from_scenario metodunu cagir

        Args:
            scenario_name: Senaryo adi (ornegin 'scenario_a').

        Raises:
            FileNotFoundError: JSON dosyasi bulunamazsa.
            json.JSONDecodeError: JSON parse hatasi.
        """
        file_path = config.MOCK_DATA_DIR / f"{scenario_name}.json"

        with open(file_path, "r", encoding="utf-8") as f:
            self.scenario_data = json.load(f)

        self.firebase.load_from_scenario(self.scenario_data)
        self.instana.load_from_scenario(self.scenario_data)
        self.dataroid.load_from_scenario(self.scenario_data)
        self.logs.load_from_scenario(self.scenario_data)

    def get_all_metrics(self) -> list[NormalizedMetric]:
        """4 adapter'dan tum metrikleri birlestirir.

        Returns:
            Tum kaynaklardan gelen NormalizedMetric listesi.
        """
        all_metrics: list[NormalizedMetric] = []
        all_metrics.extend(self.firebase.get_all())
        all_metrics.extend(self.instana.get_all())
        all_metrics.extend(self.dataroid.get_all())
        all_metrics.extend(self.logs.get_all())
        return all_metrics

    def get_by_source(self, source: Source) -> list[NormalizedMetric]:
        """Kaynaga gore filtrele.

        Args:
            source: Kaynak enum degeri.

        Returns:
            Ilgili adapter'dan tum metrikler.
        """
        adapter = self.get_adapter(source)
        return adapter.get_all()

    def get_by_platform(self, platform: Platform) -> list[NormalizedMetric]:
        """Platforma gore filtrele.

        Tum adapter'lardaki metrikleri platform bazinda filtreler.

        Args:
            platform: Platform enum degeri.

        Returns:
            Filtrelenmis metrik listesi.
        """
        result: list[NormalizedMetric] = []
        result.extend(self.firebase.get_by_platform(platform))
        result.extend(self.instana.get_by_platform(platform))
        result.extend(self.dataroid.get_by_platform(platform))
        # LogAdapter'da get_by_platform yok, manuel filtrele
        result.extend(
            [m for m in self.logs.get_all() if m.platform == platform]
        )
        return result

    def get_versions(self) -> dict[str, str]:
        """Senaryo app versiyonlarini dondur.

        Returns:
            {'old': '12.3.1', 'new': '12.3.2'}
        """
        return dict(self.scenario_data.get("app_versions", {}))

    def get_scenario_info(self) -> dict[str, str]:
        """Senaryo meta bilgilerini dondur.

        Returns:
            {'scenario_name': ..., 'description': ..., 'expected_decision': ...}
        """
        return {
            "scenario_name": self.scenario_data.get("scenario_name", ""),
            "description": self.scenario_data.get("description", ""),
            "expected_decision": self.scenario_data.get("expected_decision", ""),
        }

    def get_version_comparison_all(self) -> list[dict[str, Any]]:
        """Tum adapter'lardan tum metrikler icin version comparison topla.

        Her adapter'in her metrigi icin get_version_comparison cagir.
        Firebase ve Dataroid icin device bazli breakdown da ekle.

        Returns:
            [
                {
                    'source': 'firebase', 'metric_name': 'crash_rate',
                    'platform': 'android', 'device_model': 'Samsung Galaxy S24',
                    'old_avg': 0.02, 'new_avg': 0.025, 'pct_change': 25.0
                },
                ...
            ]
        """
        versions = self.get_versions()
        old_v = versions["old"]
        new_v = versions["new"]

        comparisons: list[dict[str, Any]] = []

        # Firebase - cihaz bazli karsilastirma
        comparisons.extend(
            self._compute_device_specific_comparisons(
                self.firebase, Source.FIREBASE, old_v, new_v
            )
        )

        # Instana - platform bazli karsilastirma
        comparisons.extend(
            self._compute_platform_only_comparisons(
                self.instana, Source.INSTANA, old_v, new_v
            )
        )

        # Dataroid - cihaz bazli karsilastirma
        comparisons.extend(
            self._compute_device_specific_comparisons(
                self.dataroid, Source.DATAROID, old_v, new_v
            )
        )

        # Logs - platform bazli karsilastirma
        comparisons.extend(
            self._compute_platform_only_comparisons(
                self.logs, Source.LOGS, old_v, new_v
            )
        )

        return comparisons

    def get_adapter(
        self, source: Source
    ) -> FirebaseAdapter | InstanaAdapter | DataroidAdapter | LogAdapter:
        """Source enum'a gore adapter instance dondur.

        Args:
            source: Kaynak enum degeri.

        Returns:
            Ilgili adapter instance.

        Raises:
            KeyError: Bilinmeyen kaynak.
        """
        adapters = {
            Source.FIREBASE: self.firebase,
            Source.INSTANA: self.instana,
            Source.DATAROID: self.dataroid,
            Source.LOGS: self.logs,
        }
        return adapters[source]

    # ------------------------------------------------------------------
    # PRIVATE METODLAR
    # ------------------------------------------------------------------

    def _compute_device_specific_comparisons(
        self,
        adapter: FirebaseAdapter | DataroidAdapter,
        source: Source,
        old_version: str,
        new_version: str,
    ) -> list[dict[str, Any]]:
        """Cihaz bazli kaynak icin tum (metric, platform, device) karsilastirmalarini hesapla.

        Args:
            adapter: Firebase veya Dataroid adapter.
            source: Kaynak enum degeri.
            old_version: Eski versiyon.
            new_version: Yeni versiyon.

        Returns:
            Karsilastirma dict listesi.
        """
        comparisons: list[dict[str, Any]] = []
        old_metrics = adapter.get_by_version(old_version)

        # Benzersiz (metric_name, platform, device_model) tuple'lari bul
        dimension_tuples: set[tuple[str, Platform, str]] = set()
        for m in old_metrics:
            dimension_tuples.add((m.metric_name, m.platform, m.device_model))

        for metric_name, platform, device_model in sorted(dimension_tuples):
            # Eski versiyon degerleri
            old_values = [
                m.metric_value
                for m in old_metrics
                if m.metric_name == metric_name
                and m.platform == platform
                and m.device_model == device_model
            ]
            # Yeni versiyon degerleri
            new_values = [
                m.metric_value
                for m in adapter.get_by_version(new_version)
                if m.metric_name == metric_name
                and m.platform == platform
                and m.device_model == device_model
            ]

            if not old_values or not new_values:
                continue

            old_avg = sum(old_values) / len(old_values)
            new_avg = sum(new_values) / len(new_values)

            if old_avg == 0.0:
                pct_change = 0.0
            else:
                pct_change = ((new_avg - old_avg) / old_avg) * 100.0

            comparisons.append(
                {
                    "source": source.value,
                    "metric_name": metric_name,
                    "platform": platform.value,
                    "device_model": device_model,
                    "old_avg": round(old_avg, 6),
                    "new_avg": round(new_avg, 6),
                    "pct_change": round(pct_change, 2),
                }
            )

        return comparisons

    def _compute_platform_only_comparisons(
        self,
        adapter: InstanaAdapter | LogAdapter,
        source: Source,
        old_version: str,
        new_version: str,
    ) -> list[dict[str, Any]]:
        """Platform bazli kaynak icin tum (metric, platform) karsilastirmalarini hesapla.

        Args:
            adapter: Instana veya Log adapter.
            source: Kaynak enum degeri.
            old_version: Eski versiyon.
            new_version: Yeni versiyon.

        Returns:
            Karsilastirma dict listesi.
        """
        comparisons: list[dict[str, Any]] = []
        old_metrics = adapter.get_by_version(old_version)

        # Benzersiz (metric_name, platform) tuple'lari bul
        dimension_tuples: set[tuple[str, Platform]] = set()
        for m in old_metrics:
            dimension_tuples.add((m.metric_name, m.platform))

        for metric_name, platform in sorted(dimension_tuples):
            old_values = [
                m.metric_value
                for m in old_metrics
                if m.metric_name == metric_name and m.platform == platform
            ]
            new_values = [
                m.metric_value
                for m in adapter.get_by_version(new_version)
                if m.metric_name == metric_name and m.platform == platform
            ]

            if not old_values or not new_values:
                continue

            old_avg = sum(old_values) / len(old_values)
            new_avg = sum(new_values) / len(new_values)

            if old_avg == 0.0:
                pct_change = 0.0
            else:
                pct_change = ((new_avg - old_avg) / old_avg) * 100.0

            comparisons.append(
                {
                    "source": source.value,
                    "metric_name": metric_name,
                    "platform": platform.value,
                    "device_model": "all",
                    "old_avg": round(old_avg, 6),
                    "new_avg": round(new_avg, 6),
                    "pct_change": round(pct_change, 2),
                }
            )

        return comparisons
