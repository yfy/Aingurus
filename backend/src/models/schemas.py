"""AINGurus Pydantic Schemas"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field
from .enums import Platform, Source, MetricType, Decision, Severity


class NormalizedMetric(BaseModel):
    """Normalized metric format from all data sources."""
    timestamp: datetime
    app_version: str
    platform: Platform
    source: Source
    metric_name: str
    metric_value: float
    metric_type: MetricType
    device_model: str = "all"
    os_version: str = "all"
    segment: str = "all"


class SignalChange(BaseModel):
    """Version-over-version metric change."""
    metric_name: str
    source: Source
    platform: Platform
    old_value: float
    new_value: float
    pct_change: float
    severity: Severity
    segment: str = "all"


class CorrelationResult(BaseModel):
    """Correlated signal pair."""
    signal_a: str
    signal_b: str
    source_a: Source
    source_b: Source
    correlation_score: float
    time_window_minutes: int = 15
    affected_platforms: list[Platform] = []


class PlatformDecision(BaseModel):
    """Per-platform rollout decision result."""
    decision: Decision
    score: int = Field(ge=0, le=100)
    should_halt_rollout: bool = False
    top_signals: list[dict[str, Any]] = []
    affected_segments: list[str] = []
    affected_users: int = 0
    recommendation: str = ""


class RiskAssessment(BaseModel):
    """Full risk assessment result."""
    score: int = Field(ge=0, le=100)
    decision: Decision
    top_signals: list[SignalChange] = []
    correlations: list[CorrelationResult] = []
    affected_platforms: list[Platform] = []
    affected_segments: list[str] = []
    estimated_affected_users: int = 0
    explanation: str = ""
    platform_decisions: dict[str, PlatformDecision] = {}


class ScenarioInfo(BaseModel):
    """Scenario metadata."""
    name: str
    description: str
    expected_decision: Decision
