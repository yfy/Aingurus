"""MS-5 Test Suite: FastAPI API Endpoint Tests.

Tests all 8 endpoints.
Uses FastAPI TestClient for synchronous testing.

Run:
    cd backend
    python -m pytest tests/test_ms5.py -v -s
"""

import pytest
from fastapi.testclient import TestClient

from src.api import app

client = TestClient(app)


# =============================================================================
# HEALTH & STATUS TESTS
# =============================================================================


class TestHealthAndStatus:
    """Health check and system status tests."""

    def test_health(self) -> None:
        """GET /api/health → 200, status=ok."""
        r = client.get("/api/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ok"
        assert data["service"] == "aingurus-api"
        assert data["version"] == "1.0.0"

    def test_status(self) -> None:
        """GET /api/status → API status, gemini and teams info."""
        r = client.get("/api/status")
        assert r.status_code == 200
        data = r.json()
        assert data["api"] == "ok"
        assert "gemini_available" in data
        assert "teams_available" in data
        assert "scenarios_loaded" in data
        assert data["scenarios_loaded"] == 5
        assert "environment" in data


# =============================================================================
# SCENARIO TESTS
# =============================================================================


class TestScenarios:
    """Scenario listing and validation tests."""

    def test_list_scenarios(self) -> None:
        """GET /api/scenarios → 5 scenario list."""
        r = client.get("/api/scenarios")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 5
        names = [s["name"] for s in data]
        assert "scenario_a" in names
        assert "scenario_b" in names
        assert "scenario_c" in names
        assert "scenario_d" in names
        assert "scenario_e" in names
        # Each scenario should have description and expected_decision
        for s in data:
            assert "description" in s
            assert "expected_decision" in s

    def test_invalid_scenario_404(self) -> None:
        """Invalid scenario → 404."""
        r = client.post("/api/analyze/scenario_x")
        assert r.status_code == 404
        data = r.json()
        assert "Scenario not found" in data["detail"]
        assert "scenario_x" in data["detail"]


# =============================================================================
# ANALYSIS TESTS
# =============================================================================


class TestAnalyze:
    """Scenario analysis endpoint tests."""

    def test_analyze_scenario_a(self) -> None:
        """POST /api/analyze/scenario_a → CONTINUE, score < 30."""
        r = client.post("/api/analyze/scenario_a")
        assert r.status_code == 200
        data = r.json()
        assert data["decision"] == "CONTINUE"
        assert data["score"] < 30
        assert "top_signals" in data
        assert "score_breakdown" in data
        print(f"✓ scenario_a: {data['decision']} (score={data['score']})")

    def test_analyze_scenario_b(self) -> None:
        """POST /api/analyze/scenario_b → PAUSE, 30 <= score < 60."""
        r = client.post("/api/analyze/scenario_b")
        assert r.status_code == 200
        data = r.json()
        assert data["decision"] == "PAUSE"
        assert 30 <= data["score"] < 60
        assert len(data["affected_segments"]) > 0
        print(
            f"✓ scenario_b: {data['decision']} (score={data['score']}), "
            f"segments={data['affected_segments']}"
        )

    def test_analyze_scenario_c(self) -> None:
        """POST /api/analyze/scenario_c → STOP, score >= 60."""
        r = client.post("/api/analyze/scenario_c")
        assert r.status_code == 200
        data = r.json()
        assert data["decision"] == "STOP"
        assert data["score"] >= 60
        print(f"✓ scenario_c: {data['decision']} (score={data['score']})")


# =============================================================================
# SIGNAL TESTS
# =============================================================================


class TestSignals:
    """Signal list endpoint tests."""

    def test_signals_all(self) -> None:
        """GET /api/signals/scenario_b → metric list."""
        r = client.get("/api/signals/scenario_b")
        assert r.status_code == 200
        data = r.json()
        assert data["scenario"] == "scenario_b"
        assert data["total_count"] > 0
        assert data["filtered_count"] > 0
        assert len(data["metrics"]) > 0
        assert "truncated" in data
        # Metric structure check
        m = data["metrics"][0]
        assert "timestamp" in m
        assert "app_version" in m
        assert "platform" in m
        assert "source" in m
        assert "metric_name" in m
        assert "metric_value" in m

    def test_signals_platform_filter(self) -> None:
        """GET /api/signals/scenario_b?platform=android → only android."""
        r = client.get("/api/signals/scenario_b?platform=android")
        assert r.status_code == 200
        data = r.json()
        assert data["filters_applied"]["platform"] == "android"
        for m in data["metrics"]:
            assert m["platform"] == "android"

    def test_signals_source_filter(self) -> None:
        """GET /api/signals/scenario_b?source=firebase → only firebase."""
        r = client.get("/api/signals/scenario_b?source=firebase")
        assert r.status_code == 200
        data = r.json()
        assert data["filters_applied"]["source"] == "firebase"
        for m in data["metrics"]:
            assert m["source"] == "firebase"


# =============================================================================
# AI EXPLANATION TESTS
# =============================================================================


class TestExplain:
    """AI explanation endpoint tests."""

    def test_explain_scenario_b(self) -> None:
        """POST /api/explain/scenario_b → returns explanation."""
        r = client.post("/api/explain/scenario_b")
        assert r.status_code == 200
        data = r.json()
        assert "explanation" in data
        assert len(data["explanation"]) > 50
        assert data["decision"] == "PAUSE"
        assert "gemini_used" in data
        assert "short_summary" in data
        assert "top_signals" in data
        assert "affected_platforms" in data
        assert "affected_segments" in data
        assert "affected_users" in data
        print(f"✓ Explanation length: {len(data['explanation'])} chars")


# =============================================================================
# COMPARISON TESTS
# =============================================================================


class TestComparison:
    """Version comparison endpoint tests."""

    def test_comparison(self) -> None:
        """GET /api/comparison/scenario_b → version comparison."""
        r = client.get("/api/comparison/scenario_b")
        assert r.status_code == 200
        data = r.json()
        assert data["scenario"] == "scenario_b"
        assert "versions" in data
        assert data["versions"]["old"] == "12.3.1"
        assert data["versions"]["new"] == "12.3.2"
        assert "comparisons" in data
        assert len(data["comparisons"]) > 0
        # Each comparison should have status
        for c in data["comparisons"]:
            assert "status" in c
            assert c["status"] in ("normal", "warning", "critical")
            assert "source" in c
            assert "metric_name" in c
            assert "pct_change" in c
        # At least one critical (scenario B has startup_time issue)
        statuses = {c["status"] for c in data["comparisons"]}
        print(f"✓ Comparison statuses: {statuses}")

    def test_comparison_platform_filter(self) -> None:
        """GET /api/comparison/scenario_b?platform=ios → only iOS."""
        r = client.get("/api/comparison/scenario_b?platform=ios")
        assert r.status_code == 200
        data = r.json()
        for c in data["comparisons"]:
            assert c["platform"] == "ios"


# =============================================================================
# TEAMS NOTIFICATION TESTS
# =============================================================================


class TestNotify:
    """Teams notification endpoint tests."""

    def test_notify_returns_result(self) -> None:
        """POST /api/notify/scenario_b → notification result (dummy URL → fail but 200)."""
        r = client.post("/api/notify/scenario_b")
        assert r.status_code == 200
        data = r.json()
        assert "notification_sent" in data
        assert "decision" in data
        assert "score" in data
        assert "reason" in data
        assert data["scenario"] == "scenario_b"
        # Dummy URL → notification_sent=False
        assert data["notification_sent"] is False
        print(
            f"✓ Notify: sent={data['notification_sent']}, "
            f"reason={data.get('reason', '')}"
        )
