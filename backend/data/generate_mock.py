#!/usr/bin/env python3
"""
AINGurus Mock Data Generator

This script generates mock monitoring data for 5 scenarios:
  - scenario_a: Normal rollout (CONTINUE)
  - scenario_b: Silent degradation - cohort-based issues on budget devices (PAUSE)
  - scenario_c: Critical failure - severe degradation across all platforms (STOP)
  - scenario_d: Android-only failure - iOS unaffected (STOP)
  - scenario_e: iOS-only degradation - Android unaffected (PAUSE)

Usage:
  python generate_mock.py

Each scenario contains a 48-hour time series (15-minute intervals, 192 data points).
Version v_old (12.3.1) is the baseline reference, v_new (12.3.2) varies by scenario.
"""

import json
import math
import os
import random
from datetime import datetime, timedelta
from typing import Any

random.seed(42)

# ==============================================================================
# CONSTANTS
# ==============================================================================

START_TIME = datetime(2026, 2, 8, 0, 0, 0)
HOURS = 48
INTERVAL_MINUTES = 15
TOTAL_POINTS = HOURS * 60 // INTERVAL_MINUTES  # 192

APP_VERSIONS = {"old": "12.3.1", "new": "12.3.2"}

# Device definitions
DEVICES: dict[str, list[dict[str, str]]] = {
    "android": [
        {
            "device_model": "Samsung Galaxy S24",
            "os_version": "Android 14",
            "segment": "flagship",
        },
        {
            "device_model": "Samsung Galaxy A14",
            "os_version": "Android 13",
            "segment": "budget",
        },
        {
            "device_model": "Google Pixel 8",
            "os_version": "Android 14",
            "segment": "stock",
        },
    ],
    "ios": [
        {
            "device_model": "iPhone 15",
            "os_version": "iOS 17",
            "segment": "flagship",
        },
        {
            "device_model": "iPhone SE",
            "os_version": "iOS 17",
            "segment": "budget",
        },
        {
            "device_model": "iPad Air",
            "os_version": "iPadOS 17",
            "segment": "tablet",
        },
    ],
}

# Firebase baseline metrics (per platform)
FIREBASE_BASELINES: dict[str, dict[str, dict[str, Any]]] = {
    "android": {
        "crash_rate": {"baseline": 0.02, "metric_type": "error"},
        "anr_rate": {"baseline": 0.01, "metric_type": "error"},
        "startup_time": {"baseline": 1800, "metric_type": "performance"},
        "screen_render_time": {"baseline": 16, "metric_type": "performance"},
    },
    "ios": {
        "crash_rate": {"baseline": 0.015, "metric_type": "error"},
        "hang_rate": {"baseline": 0.008, "metric_type": "error"},
        "launch_time": {"baseline": 1500, "metric_type": "performance"},
        "screen_render_time": {"baseline": 14, "metric_type": "performance"},
    },
}

# Instana baseline metrics (platform agnostic, generated separately per platform)
INSTANA_BASELINES: dict[str, dict[str, Any]] = {
    "api_latency_auth": {
        "baseline": 220,
        "metric_type": "performance",
        "metric_name": "api_latency",
        "endpoint": "auth-service",
    },
    "api_latency_transfer": {
        "baseline": 180,
        "metric_type": "performance",
        "metric_name": "api_latency",
        "endpoint": "transfer-service",
    },
    "error_rate": {"baseline": 0.005, "metric_type": "error"},
    "dependency_health": {"baseline": 0.99, "metric_type": "performance"},
}

# Dataroid baseline metrics
DATAROID_BASELINES: dict[str, dict[str, Any]] = {
    "funnel_completion": {"baseline": 0.97, "metric_type": "behavioral"},
    "session_duration": {"baseline": 300, "metric_type": "behavioral"},
}

# Log baseline metrics
LOG_BASELINES: dict[str, dict[str, Any]] = {
    "domain_error_count": {"baseline": 5, "metric_type": "error"},
}

LOG_ERROR_SIGNATURES = [
    "SGK_QUERY_TIMEOUT",
    "AUTH_TOKEN_EXPIRED",
    "TRANSFER_VALIDATION_FAIL",
]


# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================


def generate_timeseries() -> list[datetime]:
    """Generate a 48-hour time series (15-minute intervals, 192 data points).

    Returns:
        A list of 192 datetime objects.
    """
    return [START_TIME + timedelta(minutes=i * INTERVAL_MINUTES) for i in range(TOTAL_POINTS)]


def add_noise(value: float, noise_pct: float = 0.05) -> float:
    """Add random noise of +/-noise_pct to the value.

    Args:
        value: Base value.
        noise_pct: Noise percentage (0.05 = +/-5%).

    Returns:
        Value with noise added.
    """
    noise = value * random.uniform(-noise_pct, noise_pct)
    return value + noise


def time_of_day_factor(ts: datetime, metric_name: str) -> float:
    """Generate a natural drop factor for nighttime hours.

    Between 00:00-06:00, session_duration and funnel_completion naturally
    produce lower values. Also adds a slight increase for startup_time/launch_time
    during morning hours.

    Args:
        ts: Timestamp.
        metric_name: Metric name.

    Returns:
        Multiplier factor (1.0 = no change).
    """
    hour = ts.hour

    if metric_name in ("session_duration", "funnel_completion"):
        # Night 00-06: 20-30% drop, sinusoidal transition
        if 0 <= hour < 6:
            depth = 0.25  # 25% drop
            factor = 1.0 - depth * math.sin(math.pi * (hour + 1) / 7)
            return factor
        return 1.0

    if metric_name in ("startup_time", "launch_time"):
        # Morning 07-09: 5-10% increase (cold start effect)
        if 7 <= hour <= 9:
            return 1.0 + 0.07 * math.sin(math.pi * (hour - 7) / 2)
        return 1.0

    return 1.0


def get_scenario_multiplier(
    scenario: str,
    version: str,
    platform: str,
    device_model: str,
    metric_key: str,
    source: str,
) -> float:
    """Return the metric multiplier based on scenario, version, and device.

    This function determines the change multipliers to apply to v_new
    for each scenario. v_old always returns 1.0 (baseline).

    Args:
        scenario: Scenario name (scenario_a, scenario_b, scenario_c, scenario_d, scenario_e).
        version: App version (old or new).
        platform: Platform (android or ios).
        device_model: Device model.
        metric_key: Metric key name.
        source: Source name (firebase, instana, dataroid, logs).

    Returns:
        Multiplier to apply to the baseline value.
    """
    # v_old is always baseline
    if version == "old":
        return 1.0

    # Scenario A: v_new is also baseline (+/-5% noise is already added)
    if scenario == "scenario_a":
        return 1.0

    # ------------------------------------------------------------------
    # Scenario B: Silent Degradation
    # ------------------------------------------------------------------
    if scenario == "scenario_b":
        # Firebase - Android Samsung A14 segment
        if source == "firebase" and platform == "android" and "A14" in device_model:
            if metric_key == "startup_time":
                return 2900 / 1800  # +61%
            if metric_key == "screen_render_time":
                return 28 / 16  # +75%
            if metric_key == "crash_rate":
                return 0.025 / 0.02  # minimal increase
            return 1.0

        # Firebase - iOS iPhone SE segment
        if source == "firebase" and platform == "ios" and "iPhone SE" in device_model:
            if metric_key == "launch_time":
                return 2175 / 1500  # +45%
            if metric_key == "screen_render_time":
                return 22 / 14  # +57%
            if metric_key == "crash_rate":
                return 0.018 / 0.015  # minimal increase
            return 1.0

        # Instana - auth-service all platforms
        if source == "instana" and metric_key == "api_latency_auth":
            return 339 / 220  # +54%
        if source == "instana" and metric_key == "error_rate":
            return 0.008 / 0.005  # slight increase

        # Dataroid - Samsung A14
        if source == "dataroid" and platform == "android" and "A14" in device_model:
            if metric_key == "funnel_completion":
                return 0.86 / 0.97  # -11pp
            return 1.0

        # Dataroid - iPhone SE
        if source == "dataroid" and platform == "ios" and "iPhone SE" in device_model:
            if metric_key == "funnel_completion":
                return 0.89 / 0.97  # -8pp
            return 1.0

        # Dataroid - other devices minimal drop
        if source == "dataroid" and metric_key == "funnel_completion":
            return 0.95 / 0.97  # minimal

        # Logs - slight increase
        if source == "logs" and metric_key == "domain_error_count":
            return 8 / 5  # slight increase

        return 1.0

    # ------------------------------------------------------------------
    # Scenario C: Critical Failure
    # ------------------------------------------------------------------
    if scenario == "scenario_c":
        # Firebase - Android
        if source == "firebase" and platform == "android":
            if metric_key == "crash_rate":
                return 0.10 / 0.02  # x5
            if metric_key == "anr_rate":
                return 0.05 / 0.01  # x5
            if metric_key == "startup_time":
                return 4500 / 1800  # +150%
            if metric_key == "screen_render_time":
                return 3.0  # severe increase
            return 1.0

        # Firebase - iOS
        if source == "firebase" and platform == "ios":
            if metric_key == "crash_rate":
                return 0.06 / 0.015  # x4
            if metric_key == "hang_rate":
                return 0.04 / 0.008  # x5
            if metric_key == "launch_time":
                return 3750 / 1500  # +150%
            if metric_key == "screen_render_time":
                return 3.0
            return 1.0

        # Instana - all metrics degraded
        if source == "instana":
            if metric_key == "api_latency_auth":
                return 660 / 220  # +200%
            if metric_key == "api_latency_transfer":
                return 540 / 180  # +200%
            if metric_key == "error_rate":
                return 0.015 / 0.005  # +200%
            if metric_key == "dependency_health":
                return 0.85 / 0.99  # -14%
            return 1.0

        # Dataroid - Android
        if source == "dataroid" and platform == "android":
            if metric_key == "funnel_completion":
                return 0.67 / 0.97  # -30pp
            if metric_key == "session_duration":
                return 180 / 300  # -40%
            return 1.0

        # Dataroid - iOS
        if source == "dataroid" and platform == "ios":
            if metric_key == "funnel_completion":
                return 0.69 / 0.97  # -28pp
            if metric_key == "session_duration":
                return 180 / 300  # -40%
            return 1.0

        # Logs
        if source == "logs" and metric_key == "domain_error_count":
            return 45 / 5  # x9

        return 1.0

    # ------------------------------------------------------------------
    # Scenario D: Android-Only Failure
    # ------------------------------------------------------------------
    if scenario == "scenario_d":
        # Android Firebase (BAD)
        if source == "firebase" and platform == "android":
            if metric_key == "crash_rate":
                return 0.12 / 0.02   # x6
            if metric_key == "anr_rate":
                return 0.06 / 0.01   # x6
            if metric_key == "startup_time":
                return 4200 / 1800   # +133%
            if metric_key == "screen_render_time":
                return 38 / 16       # +137%
            return 1.0
        # iOS Firebase (NORMAL)
        if source == "firebase" and platform == "ios":
            return 1.0
        # Android Dataroid (BAD)
        if source == "dataroid" and platform == "android":
            if metric_key == "funnel_completion":
                return 0.62 / 0.97   # -36pp
            if metric_key == "session_duration":
                return 160 / 300     # -47%
            return 1.0
        # iOS Dataroid (NORMAL)
        if source == "dataroid" and platform == "ios":
            return 1.0
        # Instana (mild backend degradation from Android requests)
        if source == "instana":
            if metric_key == "api_latency_auth":
                return 250 / 220     # +14%
            if metric_key == "error_rate":
                return 0.006 / 0.005  # +20%
            if metric_key == "dependency_health":
                return 0.97 / 0.99
            return 1.0
        # Logs (mild increase)
        if source == "logs" and metric_key == "domain_error_count":
            return 8 / 5            # +60%
        return 1.0

    # ------------------------------------------------------------------
    # Scenario E: iOS-Only Degradation
    # ------------------------------------------------------------------
    if scenario == "scenario_e":
        # Android Firebase (NORMAL)
        if source == "firebase" and platform == "android":
            return 1.0
        # iOS Firebase (DEGRADED)
        if source == "firebase" and platform == "ios":
            if metric_key == "crash_rate":
                return 0.028 / 0.015  # +87%
            if metric_key == "hang_rate":
                return 0.025 / 0.008  # +212%
            if metric_key == "launch_time":
                return 2850 / 1500    # +90%
            if metric_key == "screen_render_time":
                return 26 / 14        # +86%
            return 1.0
        # Android Dataroid (NORMAL)
        if source == "dataroid" and platform == "android":
            return 1.0
        # iOS Dataroid (DEGRADED)
        if source == "dataroid" and platform == "ios":
            if metric_key == "funnel_completion":
                return 0.82 / 0.97   # -15pp
            if metric_key == "session_duration":
                return 210 / 300     # -30%
            return 1.0
        # Instana (mild backend impact)
        if source == "instana":
            if metric_key == "api_latency_auth":
                return 240 / 220     # +9%
            if metric_key == "error_rate":
                return 0.006 / 0.005  # +20%
            if metric_key == "dependency_health":
                return 0.97 / 0.99
            return 1.0
        # Logs (mild increase)
        if source == "logs" and metric_key == "domain_error_count":
            return 7 / 5            # +40%
        return 1.0

    return 1.0


def clamp(value: float, min_val: float, max_val: float) -> float:
    """Clamp a value between min and max.

    Args:
        value: Value to clamp.
        min_val: Minimum value.
        max_val: Maximum value.

    Returns:
        Clamped value.
    """
    return max(min_val, min(max_val, value))


def make_metric(
    ts: datetime,
    app_version: str,
    platform: str,
    source: str,
    metric_name: str,
    metric_value: float,
    metric_type: str,
    device_model: str,
    os_version: str,
    segment: str,
) -> dict[str, Any]:
    """Create a NormalizedMetric-compatible dict.

    Args:
        ts: Timestamp.
        app_version: App version.
        platform: Platform name.
        source: Source name.
        metric_name: Metric name.
        metric_value: Metric value.
        metric_type: Metric type.
        device_model: Device model.
        os_version: OS version.
        segment: User segment.

    Returns:
        Dict in NormalizedMetric format.
    """
    return {
        "timestamp": ts.isoformat(),
        "app_version": app_version,
        "platform": platform,
        "source": source,
        "metric_name": metric_name,
        "metric_value": round(metric_value, 4),
        "metric_type": metric_type,
        "device_model": device_model,
        "os_version": os_version,
        "segment": segment,
    }


# ==============================================================================
# SOURCE-BASED METRIC GENERATION
# ==============================================================================


def generate_firebase_metrics(
    scenario: str,
    version: str,
    platform: str,
    device: dict[str, str],
    timestamps: list[datetime],
) -> list[dict[str, Any]]:
    """Generate Firebase metrics.

    For each device, generates crash_rate, anr_rate/hang_rate, startup_time/launch_time,
    screen_render_time metrics for 192 time points.

    Args:
        scenario: Scenario name.
        version: old or new.
        platform: android or ios.
        device: Device info dict.
        timestamps: Time series.

    Returns:
        List of NormalizedMetric dicts.
    """
    metrics: list[dict[str, Any]] = []
    app_version = APP_VERSIONS[version]
    baselines = FIREBASE_BASELINES[platform]

    for metric_key, info in baselines.items():
        baseline = info["baseline"]
        metric_type = info["metric_type"]

        multiplier = get_scenario_multiplier(
            scenario, version, platform, device["device_model"], metric_key, "firebase"
        )

        for ts in timestamps:
            tod_factor = time_of_day_factor(ts, metric_key)
            value = baseline * multiplier * tod_factor
            value = add_noise(value, 0.05)

            # Clamp rate metrics to 0-1
            if metric_key in ("crash_rate", "anr_rate", "hang_rate"):
                value = clamp(value, 0.0, 1.0)
            # Performance metrics cannot be negative
            elif metric_key in ("startup_time", "launch_time", "screen_render_time"):
                value = max(0.0, value)

            metrics.append(
                make_metric(
                    ts=ts,
                    app_version=app_version,
                    platform=platform,
                    source="firebase",
                    metric_name=metric_key,
                    metric_value=value,
                    metric_type=metric_type,
                    device_model=device["device_model"],
                    os_version=device["os_version"],
                    segment=device["segment"],
                )
            )

    return metrics


def generate_instana_metrics(
    scenario: str,
    version: str,
    platform: str,
    device: dict[str, str],
    timestamps: list[datetime],
) -> list[dict[str, Any]]:
    """Generate Instana metrics.

    Generates api_latency (auth-service, transfer-service), error_rate, and
    dependency_health metrics. Platform agnostic but separate data points
    are generated per platform.

    Args:
        scenario: Scenario name.
        version: old or new.
        platform: android or ios.
        device: Device info dict.
        timestamps: Time series.

    Returns:
        List of NormalizedMetric dicts.
    """
    metrics: list[dict[str, Any]] = []
    app_version = APP_VERSIONS[version]

    for metric_key, info in INSTANA_BASELINES.items():
        baseline = info["baseline"]
        metric_type = info["metric_type"]
        actual_name = info.get("metric_name", metric_key)

        multiplier = get_scenario_multiplier(
            scenario, version, platform, device["device_model"], metric_key, "instana"
        )

        for ts in timestamps:
            value = baseline * multiplier
            value = add_noise(value, 0.04)

            # Clamp values
            if metric_key == "error_rate":
                value = clamp(value, 0.0, 1.0)
            elif metric_key == "dependency_health":
                value = clamp(value, 0.0, 1.0)
            else:
                value = max(0.0, value)

            # Add endpoint info to metric_name for Instana metrics
            display_name = actual_name
            endpoint = info.get("endpoint")
            if endpoint:
                display_name = f"{actual_name}_{endpoint.replace('-', '_')}"

            metrics.append(
                make_metric(
                    ts=ts,
                    app_version=app_version,
                    platform=platform,
                    source="instana",
                    metric_name=display_name,
                    metric_value=value,
                    metric_type=metric_type,
                    device_model=device["device_model"],
                    os_version=device["os_version"],
                    segment=device["segment"],
                )
            )

    return metrics


def generate_dataroid_metrics(
    scenario: str,
    version: str,
    platform: str,
    device: dict[str, str],
    timestamps: list[datetime],
) -> list[dict[str, Any]]:
    """Generate Dataroid metrics.

    Generates funnel_completion (login funnel rate) and session_duration (seconds)
    metrics. Scenario differentiation is applied based on device segment.

    Args:
        scenario: Scenario name.
        version: old or new.
        platform: android or ios.
        device: Device info dict.
        timestamps: Time series.

    Returns:
        List of NormalizedMetric dicts.
    """
    metrics: list[dict[str, Any]] = []
    app_version = APP_VERSIONS[version]

    for metric_key, info in DATAROID_BASELINES.items():
        baseline = info["baseline"]
        metric_type = info["metric_type"]

        multiplier = get_scenario_multiplier(
            scenario, version, platform, device["device_model"], metric_key, "dataroid"
        )

        for ts in timestamps:
            tod_factor = time_of_day_factor(ts, metric_key)
            value = baseline * multiplier * tod_factor
            value = add_noise(value, 0.04)

            # Clamp values
            if metric_key == "funnel_completion":
                value = clamp(value, 0.0, 1.0)
            elif metric_key == "session_duration":
                value = max(0.0, value)

            metrics.append(
                make_metric(
                    ts=ts,
                    app_version=app_version,
                    platform=platform,
                    source="dataroid",
                    metric_name=metric_key,
                    metric_value=value,
                    metric_type=metric_type,
                    device_model=device["device_model"],
                    os_version=device["os_version"],
                    segment=device["segment"],
                )
            )

    return metrics


def generate_log_metrics(
    scenario: str,
    version: str,
    platform: str,
    device: dict[str, str],
    timestamps: list[datetime],
) -> list[dict[str, Any]]:
    """Generate log metrics.

    Generates domain_error_count metric. Additionally includes error_signature
    frequency as log data.

    Args:
        scenario: Scenario name.
        version: old or new.
        platform: android or ios.
        device: Device info dict.
        timestamps: Time series.

    Returns:
        List of NormalizedMetric dicts.
    """
    metrics: list[dict[str, Any]] = []
    app_version = APP_VERSIONS[version]

    # domain_error_count
    baseline = LOG_BASELINES["domain_error_count"]["baseline"]
    metric_type = LOG_BASELINES["domain_error_count"]["metric_type"]

    multiplier = get_scenario_multiplier(
        scenario, version, platform, device["device_model"], "domain_error_count", "logs"
    )

    for ts in timestamps:
        value = baseline * multiplier
        value = add_noise(value, 0.05)
        value = max(0.0, round(value, 2))

        metrics.append(
            make_metric(
                ts=ts,
                app_version=app_version,
                platform=platform,
                source="logs",
                metric_name="domain_error_count",
                metric_value=value,
                metric_type=metric_type,
                device_model=device["device_model"],
                os_version=device["os_version"],
                segment=device["segment"],
            )
        )

    # Error signature metrics
    for sig in LOG_ERROR_SIGNATURES:
        sig_baseline = 2.0  # baseline: ~2 per 15-minute interval
        sig_multiplier = 1.0

        if version == "new":
            if scenario == "scenario_b" and sig == "AUTH_TOKEN_EXPIRED":
                sig_multiplier = 3.0
            elif scenario == "scenario_c":
                sig_multiplier = 8.0
            elif scenario == "scenario_d" and sig in ("SGK_QUERY_TIMEOUT", "TRANSFER_VALIDATION_FAIL"):
                sig_multiplier = 5.0  # Android-related errors
            elif scenario == "scenario_e" and sig == "AUTH_TOKEN_EXPIRED":
                sig_multiplier = 2.5  # iOS-related errors

        for ts in timestamps:
            value = sig_baseline * sig_multiplier
            value = add_noise(value, 0.1)
            value = max(0.0, round(value, 2))

            metrics.append(
                make_metric(
                    ts=ts,
                    app_version=app_version,
                    platform=platform,
                    source="logs",
                    metric_name=f"error_signature_{sig}",
                    metric_value=value,
                    metric_type="error",
                    device_model=device["device_model"],
                    os_version=device["os_version"],
                    segment=device["segment"],
                )
            )

    return metrics


# ==============================================================================
# SCENARIO GENERATION
# ==============================================================================


def generate_scenario(
    scenario_name: str,
    description: str,
    expected_decision: str,
) -> dict[str, Any]:
    """Generate full scenario data.

    Creates NormalizedMetric data for all devices, all sources, and both
    v_old and v_new versions.

    Args:
        scenario_name: Scenario name (scenario_a through scenario_e).
        description: Scenario description.
        expected_decision: Expected decision (CONTINUE, PAUSE, STOP).

    Returns:
        Full scenario data dict.
    """
    timestamps = generate_timeseries()

    data: dict[str, list[dict[str, Any]]] = {
        "firebase": [],
        "instana": [],
        "dataroid": [],
        "logs": [],
    }

    # Platform-agnostic sources (instana, logs) device info
    platform_device: dict[str, dict[str, str]] = {
        "android": {
            "device_model": "all",
            "os_version": "all",
            "segment": "all",
        },
        "ios": {
            "device_model": "all",
            "os_version": "all",
            "segment": "all",
        },
    }

    for platform, devices in DEVICES.items():
        for device in devices:
            for version in ("old", "new"):
                # Firebase metrics - per device
                data["firebase"].extend(
                    generate_firebase_metrics(
                        scenario_name, version, platform, device, timestamps
                    )
                )

                # Dataroid metrics - per device
                data["dataroid"].extend(
                    generate_dataroid_metrics(
                        scenario_name, version, platform, device, timestamps
                    )
                )

        # Instana and Logs - once per platform (device-agnostic backend services)
        for version in ("old", "new"):
            data["instana"].extend(
                generate_instana_metrics(
                    scenario_name, version, platform, platform_device[platform], timestamps
                )
            )
            data["logs"].extend(
                generate_log_metrics(
                    scenario_name, version, platform, platform_device[platform], timestamps
                )
            )

    return {
        "scenario_name": scenario_name,
        "description": description,
        "expected_decision": expected_decision,
        "app_versions": APP_VERSIONS,
        "data": data,
    }


# ==============================================================================
# MAIN
# ==============================================================================


def main() -> None:
    """Generate scenario JSON files and write them to data/mock/."""
    scenarios = [
        ("scenario_a", "Normal rollout - all metrics within baseline", "CONTINUE"),
        ("scenario_b", "Silent degradation - cohort-based issues on budget devices", "PAUSE"),
        ("scenario_c", "Critical failure - severe degradation across all platforms", "STOP"),
        ("scenario_d", "Android-only failure - iOS unaffected", "STOP"),
        ("scenario_e", "iOS-only degradation - Android unaffected", "PAUSE"),
    ]

    mock_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mock")
    os.makedirs(mock_dir, exist_ok=True)

    for name, desc, decision in scenarios:
        print(f"Generating {name}...")
        data = generate_scenario(name, desc, decision)

        path = os.path.join(mock_dir, f"{name}.json")
        json_str = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

        with open(path, "w", encoding="utf-8") as f:
            f.write(json_str)

        # Statistics
        total_metrics = sum(len(v) for v in data["data"].values())
        file_size = len(json_str.encode("utf-8"))
        print(
            f"  -> {path}"
            f" | {total_metrics:,} metrics"
            f" | {file_size / 1024 / 1024:.2f} MB"
        )

        # Per-source breakdown
        for source, metrics_list in data["data"].items():
            platforms = set(m["platform"] for m in metrics_list)
            print(f"     {source}: {len(metrics_list):,} records, platforms: {sorted(platforms)}")

    print("\nDone! All scenario files generated successfully.")


if __name__ == "__main__":
    main()
