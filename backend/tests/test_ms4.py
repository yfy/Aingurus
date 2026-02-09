"""MS-4 Test Suite: Gemini Client, Prompts, Report Generator, Teams Notifier.

google-generativeai and httpx don't need to be installed; all tests
must pass using fallback mechanisms.

Run:
    cd backend
    python -m pytest tests/test_ms4.py -v -s
"""

import pytest

from src.ai.gemini_client import GeminiClient
from src.ai.prompts import (
    SYSTEM_PROMPT,
    FALLBACK_TEMPLATES,
    SHORT_SUMMARY_TEMPLATE,
    build_decision_prompt,
    build_teams_message_prompt,
    build_fallback_explanation,
    build_fallback_short_summary,
)
from src.ai.report_generator import ReportGenerator
from src.integration.teams_notifier import TeamsNotifier, DECISION_COLORS
from src.pipeline import get_summary


# =============================================================================
# GEMINI CLIENT TESTS
# =============================================================================


class TestGeminiClient:
    """GeminiClient tests (dummy key → fallback mode)."""

    def test_client_not_available_with_dummy_key(self) -> None:
        """Client should be available=False with a dummy API key."""
        client = GeminiClient()
        assert not client.is_available()

    def test_generate_returns_fallback(self) -> None:
        """When available=False, generate should return fallback text."""
        client = GeminiClient()
        result = client.generate("Test prompt")
        assert isinstance(result, str)
        assert len(result) > 0
        assert "fallback" in result.lower() or "not available" in result.lower()

    def test_generate_json_returns_none(self) -> None:
        """When available=False, generate_json should return None."""
        client = GeminiClient()
        result = client.generate_json("Test prompt")
        assert result is None

    def test_test_connection_unavailable(self) -> None:
        """When available=False, test_connection should return failure."""
        client = GeminiClient()
        result = client.test_connection()
        assert isinstance(result, dict)
        assert result["success"] is False
        assert result["available"] is False

    def test_fallback_response_is_string(self) -> None:
        """Fallback response should be a non-empty string."""
        response = GeminiClient._fallback_response()
        assert isinstance(response, str)
        assert len(response) > 0

    def test_is_available_returns_bool(self) -> None:
        """is_available should return a bool."""
        client = GeminiClient()
        assert isinstance(client.is_available(), bool)


# =============================================================================
# PROMPTS TESTS
# =============================================================================


class TestPrompts:
    """Prompt template and fallback tests."""

    def test_system_prompt_exists(self) -> None:
        """SYSTEM_PROMPT should be defined and not empty."""
        assert isinstance(SYSTEM_PROMPT, str)
        assert len(SYSTEM_PROMPT) > 50

    def test_system_prompt_english(self) -> None:
        """SYSTEM_PROMPT should be in English."""
        assert "rollout" in SYSTEM_PROMPT.lower() or "risk" in SYSTEM_PROMPT.lower()

    def test_fallback_templates_all_decisions(self) -> None:
        """A fallback template should exist for each decision type."""
        assert "CONTINUE" in FALLBACK_TEMPLATES
        assert "PAUSE" in FALLBACK_TEMPLATES
        assert "STOP" in FALLBACK_TEMPLATES

    def test_fallback_templates_have_placeholders(self) -> None:
        """Fallback templates should contain placeholders."""
        for decision, template in FALLBACK_TEMPLATES.items():
            assert "{score}" in template, f"{decision} template missing {{score}}"
            assert "{new_version}" in template, (
                f"{decision} template missing {{new_version}}"
            )

    def test_build_decision_prompt_scenario_a(self) -> None:
        """Decision prompt should be created for scenario A."""
        summary = get_summary("scenario_a")
        prompt = build_decision_prompt(summary)
        assert isinstance(prompt, str)
        assert len(prompt) > 100
        assert "CONTINUE" in prompt
        assert "Risk Score" in prompt

    def test_build_decision_prompt_scenario_b(self) -> None:
        """Decision prompt should be created for scenario B."""
        summary = get_summary("scenario_b")
        prompt = build_decision_prompt(summary)
        assert isinstance(prompt, str)
        assert "PAUSE" in prompt

    def test_build_decision_prompt_scenario_c(self) -> None:
        """Decision prompt should be created for scenario C."""
        summary = get_summary("scenario_c")
        prompt = build_decision_prompt(summary)
        assert isinstance(prompt, str)
        assert "STOP" in prompt

    def test_build_decision_prompt_contains_signals(self) -> None:
        """Decision prompt should contain signal information."""
        summary = get_summary("scenario_b")
        prompt = build_decision_prompt(summary)
        # Should contain signal info
        assert "Signals" in prompt or "signals" in prompt

    def test_build_decision_prompt_contains_correlations(self) -> None:
        """Decision prompt should contain correlation information."""
        summary = get_summary("scenario_b")
        prompt = build_decision_prompt(summary)
        assert "Correlation" in prompt or "correlation" in prompt

    def test_build_teams_message_prompt(self) -> None:
        """Teams message prompt should be created."""
        summary = get_summary("scenario_b")
        prompt = build_teams_message_prompt(summary)
        assert isinstance(prompt, str)
        assert len(prompt) > 50
        assert "PAUSE" in prompt

    def test_build_fallback_explanation_continue(self) -> None:
        """Fallback explanation for CONTINUE decision."""
        summary = get_summary("scenario_a")
        explanation = build_fallback_explanation(summary)
        assert isinstance(explanation, str)
        assert "CONTINUE" in explanation
        assert "12.3.2" in explanation

    def test_build_fallback_explanation_pause(self) -> None:
        """Fallback explanation for PAUSE decision."""
        summary = get_summary("scenario_b")
        explanation = build_fallback_explanation(summary)
        assert isinstance(explanation, str)
        assert "PAUSE" in explanation
        assert "12.3.2" in explanation
        # Should contain signal info
        assert "[" in explanation  # [source] format

    def test_build_fallback_explanation_stop(self) -> None:
        """Fallback explanation for STOP decision."""
        summary = get_summary("scenario_c")
        explanation = build_fallback_explanation(summary)
        assert isinstance(explanation, str)
        assert "STOP" in explanation
        assert "rolled back" in explanation.lower() or "12.3.1" in explanation

    def test_build_fallback_explanation_no_raw_placeholders(self) -> None:
        """Fallback explanation should not contain unfilled placeholders."""
        for scenario in ["scenario_a", "scenario_b", "scenario_c"]:
            summary = get_summary(scenario)
            explanation = build_fallback_explanation(summary)
            # No {key} style placeholders should remain
            assert "{score}" not in explanation, (
                f"{scenario}: {{score}} placeholder remains"
            )
            assert "{decision}" not in explanation, (
                f"{scenario}: {{decision}} placeholder remains"
            )
            assert "{new_version}" not in explanation, (
                f"{scenario}: {{new_version}} placeholder remains"
            )

    def test_build_fallback_short_summary(self) -> None:
        """Short summary fallback should be created."""
        summary = get_summary("scenario_b")
        short = build_fallback_short_summary(summary)
        assert isinstance(short, str)
        assert "PAUSE" in short
        assert "12.3.2" in short

    def test_build_fallback_short_summary_all_scenarios(self) -> None:
        """Short summary should be produced for all scenarios."""
        for scenario, expected_decision in [
            ("scenario_a", "CONTINUE"),
            ("scenario_b", "PAUSE"),
            ("scenario_c", "STOP"),
        ]:
            summary = get_summary(scenario)
            short = build_fallback_short_summary(summary)
            assert expected_decision in short, (
                f"{scenario}: {expected_decision} not found"
            )


# =============================================================================
# REPORT GENERATOR TESTS
# =============================================================================


class TestReportGenerator:
    """ReportGenerator tests (fallback mode)."""

    def setup_method(self) -> None:
        """Create generator before each test."""
        self.gen = ReportGenerator()

    def test_generate_explanation_scenario_a(self) -> None:
        """Explanation should be generated for scenario A."""
        explanation = self.gen.generate_explanation("scenario_a")
        assert isinstance(explanation, str)
        assert len(explanation) > 50
        assert "CONTINUE" in explanation

    def test_generate_explanation_scenario_b(self) -> None:
        """Explanation should be generated for scenario B."""
        explanation = self.gen.generate_explanation("scenario_b")
        assert isinstance(explanation, str)
        assert "PAUSE" in explanation

    def test_generate_explanation_scenario_c(self) -> None:
        """Explanation should be generated for scenario C."""
        explanation = self.gen.generate_explanation("scenario_c")
        assert isinstance(explanation, str)
        assert "STOP" in explanation

    def test_generate_short_summary_scenario_b(self) -> None:
        """Short summary should be generated for scenario B."""
        short = self.gen.generate_short_summary("scenario_b")
        assert isinstance(short, str)
        assert len(short) > 20
        assert "PAUSE" in short

    def test_generate_full_report_scenario_a(self) -> None:
        """Full report should be generated for scenario A."""
        report = self.gen.generate_full_report("scenario_a")
        assert isinstance(report, dict)
        # Required keys
        assert "scenario" in report
        assert "score" in report
        assert "decision" in report
        assert "explanation" in report
        assert "short_summary" in report
        assert "top_signals" in report
        assert "correlation_count" in report
        assert "affected_platforms" in report
        assert "affected_segments" in report
        assert "affected_users" in report
        assert "score_breakdown" in report
        assert "gemini_used" in report
        # Values
        assert report["decision"] == "CONTINUE"
        assert 0 <= report["score"] <= 100

    def test_generate_full_report_scenario_b(self) -> None:
        """Full report should be generated for scenario B."""
        report = self.gen.generate_full_report("scenario_b")
        assert report["decision"] == "PAUSE"
        assert 30 <= report["score"] < 60
        assert report["gemini_used"] is False  # Dummy key
        assert len(report["explanation"]) > 50
        assert len(report["short_summary"]) > 20

    def test_generate_full_report_scenario_c(self) -> None:
        """Full report should be generated for scenario C."""
        report = self.gen.generate_full_report("scenario_c")
        assert report["decision"] == "STOP"
        assert report["score"] >= 60

    def test_full_report_has_signals(self) -> None:
        """Full report should contain signals (scenarios B and C)."""
        report_b = self.gen.generate_full_report("scenario_b")
        assert len(report_b["top_signals"]) > 0

        report_c = self.gen.generate_full_report("scenario_c")
        assert len(report_c["top_signals"]) > 0

    def test_full_report_has_correlations(self) -> None:
        """Full report should contain correlation info."""
        report_b = self.gen.generate_full_report("scenario_b")
        assert report_b["correlation_count"] > 0

    def test_full_report_affected_users(self) -> None:
        """Full report should contain affected user count (B and C)."""
        report_b = self.gen.generate_full_report("scenario_b")
        assert report_b["affected_users"] > 0

    def test_gemini_used_false_with_dummy_key(self) -> None:
        """gemini_used should be False with dummy key."""
        report = self.gen.generate_full_report("scenario_a")
        assert report["gemini_used"] is False

    def test_all_scenarios_produce_reports(self) -> None:
        """Reports should be produced for all scenarios."""
        for scenario in ["scenario_a", "scenario_b", "scenario_c"]:
            report = self.gen.generate_full_report(scenario)
            assert isinstance(report, dict), f"{scenario} report generation failed"
            assert "score" in report
            assert "decision" in report
            assert "explanation" in report


# =============================================================================
# TEAMS NOTIFIER TESTS
# =============================================================================


class TestTeamsNotifier:
    """TeamsNotifier tests (dummy URL → fallback mode)."""

    def test_notifier_not_available_with_dummy_url(self) -> None:
        """Notifier should be available=False with dummy webhook URL."""
        notifier = TeamsNotifier()
        assert not notifier.is_available()

    def test_notifier_not_available_with_empty_url(self) -> None:
        """Notifier should be available=False with empty webhook URL."""
        notifier = TeamsNotifier(webhook_url="")
        assert not notifier.is_available()

    def test_notifier_not_available_with_dummy_string(self) -> None:
        """Notifier should be available=False with 'dummy' in URL."""
        notifier = TeamsNotifier(webhook_url="https://dummy-webhook.com")
        assert not notifier.is_available()

    def test_send_notification_unavailable(self) -> None:
        """When available=False, send_notification should return failure."""
        notifier = TeamsNotifier()
        report = {"decision": "PAUSE", "score": 49, "scenario": "scenario_b"}
        result = notifier.send_notification(report)
        assert isinstance(result, dict)
        assert result["success"] is False
        assert "reason" in result

    def test_test_connection_unavailable(self) -> None:
        """When available=False, test_connection should return failure."""
        notifier = TeamsNotifier()
        result = notifier.test_connection()
        assert isinstance(result, dict)
        assert result["success"] is False
        assert result["available"] is False

    def test_build_adaptive_card_structure(self) -> None:
        """Adaptive Card should be structured correctly."""
        notifier = TeamsNotifier()
        report = {
            "scenario": "scenario_b",
            "score": 49,
            "decision": "PAUSE",
            "explanation": "Test explanation text.",
            "short_summary": "Test summary.",
            "top_signals": [
                {
                    "metric": "startup_time",
                    "source": "firebase",
                    "change": "+25.0%",
                    "segment": "Samsung Galaxy A14",
                    "severity": "warning",
                }
            ],
            "correlation_count": 10,
            "correlated_sources": ["firebase", "instana"],
            "affected_platforms": ["android", "ios"],
            "affected_segments": ["Samsung Galaxy A14", "iPhone SE"],
            "affected_users": 57000,
            "score_breakdown": {},
            "gemini_used": False,
        }

        card = notifier._build_adaptive_card(report)

        # Basic structure
        assert "type" in card
        assert card["type"] == "message"
        assert "attachments" in card
        assert len(card["attachments"]) == 1

        # Adaptive Card content
        content = card["attachments"][0]["content"]
        assert content["type"] == "AdaptiveCard"
        assert content["version"] == "1.4"
        assert len(content["body"]) > 0

    def test_build_adaptive_card_all_decisions(self) -> None:
        """Adaptive Card should be created for each decision type."""
        notifier = TeamsNotifier()
        for decision in ["CONTINUE", "PAUSE", "STOP"]:
            report = {
                "scenario": "test",
                "score": 50,
                "decision": decision,
                "explanation": "Test",
                "top_signals": [],
                "correlation_count": 0,
                "correlated_sources": [],
                "affected_platforms": [],
                "affected_segments": [],
                "affected_users": 0,
            }
            card = notifier._build_adaptive_card(report)
            assert card is not None
            assert "attachments" in card

    def test_decision_colors_defined(self) -> None:
        """Colors should be defined for each decision type."""
        assert "CONTINUE" in DECISION_COLORS
        assert "PAUSE" in DECISION_COLORS
        assert "STOP" in DECISION_COLORS
        assert DECISION_COLORS["CONTINUE"] == "Good"
        assert DECISION_COLORS["PAUSE"] == "Warning"
        assert DECISION_COLORS["STOP"] == "Attention"

    def test_build_adaptive_card_with_full_report(self) -> None:
        """Adaptive Card should be created with a real report."""
        gen = ReportGenerator()
        report = gen.generate_full_report("scenario_b")
        notifier = TeamsNotifier()
        card = notifier._build_adaptive_card(report)
        assert card is not None
        content = card["attachments"][0]["content"]
        body = content["body"]
        # Should contain FactSet (general info)
        fact_sets = [item for item in body if item.get("type") == "FactSet"]
        assert len(fact_sets) > 0

    def test_unavailable_reason_no_url(self) -> None:
        """Should return appropriate reason when URL is missing."""
        notifier = TeamsNotifier(webhook_url="")
        reason = notifier._get_unavailable_reason()
        assert "webhook" in reason.lower() or "url" in reason.lower()
