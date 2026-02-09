"""AI-powered report generator.

Generates explanations and summaries via the Gemini API.
Uses fallback templates when Gemini is not available.

Usage:
    from src.ai.report_generator import ReportGenerator
    gen = ReportGenerator()
    report = gen.generate_full_report("scenario_b")
    print(report["explanation"])
"""

from __future__ import annotations

import logging
from typing import Any

from .gemini_client import GeminiClient
from .prompts import (
    SYSTEM_PROMPT,
    build_decision_prompt,
    build_teams_message_prompt,
    build_fallback_explanation,
    build_fallback_short_summary,
)
from ..pipeline import get_summary, run_analysis

logger = logging.getLogger(__name__)


class ReportGenerator:
    """AI-powered report generator.

    Uses AI explanations when Gemini API is available,
    falls back to templates otherwise.
    Always returns a consistent report dict.

    Usage:
        gen = ReportGenerator()
        report = gen.generate_full_report("scenario_b")
    """

    def __init__(self, client: GeminiClient | None = None) -> None:
        """Create the report generator.

        Args:
            client: Optional GeminiClient instance. A new one is created if None.
        """
        self.client = client if client is not None else GeminiClient()

    def generate_explanation(self, scenario_name: str) -> str:
        """Generate a detailed decision explanation for a scenario.

        Uses AI explanation if Gemini is available, otherwise falls back to a template.

        Args:
            scenario_name: Scenario name (scenario_a, scenario_b, scenario_c).

        Returns:
            Decision explanation text.
        """
        summary = get_summary(scenario_name)

        if self.client.is_available():
            try:
                prompt = build_decision_prompt(summary)
                response = self.client.generate(
                    prompt, system_instruction=SYSTEM_PROMPT
                )
                if response and response != self.client._fallback_response():
                    logger.info(
                        "Gemini explanation generated successfully: %s",
                        scenario_name,
                    )
                    return response
            except Exception as exc:
                logger.error(
                    "Gemini explanation generation error: %s", exc
                )

        # Fallback
        logger.info(
            "Using fallback explanation: %s", scenario_name
        )
        return build_fallback_explanation(summary)

    def generate_short_summary(self, scenario_name: str) -> str:
        """Generate a short summary for a scenario (for Teams notification).

        Uses AI summary if Gemini is available, otherwise falls back to a template.

        Args:
            scenario_name: Scenario name.

        Returns:
            Short summary text (2-3 sentences).
        """
        summary = get_summary(scenario_name)

        if self.client.is_available():
            try:
                prompt = build_teams_message_prompt(summary)
                response = self.client.generate(
                    prompt, system_instruction=SYSTEM_PROMPT
                )
                if response and response != self.client._fallback_response():
                    logger.info(
                        "Gemini short summary generated successfully: %s",
                        scenario_name,
                    )
                    return response
            except Exception as exc:
                logger.error(
                    "Gemini short summary generation error: %s", exc
                )

        # Fallback
        logger.info(
            "Using fallback short summary: %s", scenario_name
        )
        return build_fallback_short_summary(summary)

    def generate_full_report(self, scenario_name: str) -> dict[str, Any]:
        """Generate a full report dict.

        Runs the analysis, creates AI/fallback explanation and summary,
        and collects all information into a single dict.

        Args:
            scenario_name: Scenario name.

        Returns:
            Full report dict:
                - scenario: str
                - score: int
                - decision: str
                - explanation: str (AI or fallback)
                - short_summary: str (AI or fallback)
                - top_signals: list[dict]
                - correlation_count: int
                - correlated_sources: list[str]
                - affected_platforms: list[str]
                - affected_segments: list[str]
                - affected_users: int
                - score_breakdown: dict
                - platform_decisions: dict
                - gemini_used: bool
        """
        # 1. Run analysis
        result = run_analysis(scenario_name)

        # 2. Get summary
        summary = get_summary(scenario_name)

        # 3. Generate explanation and summary
        explanation = self.generate_explanation(scenario_name)
        short_summary = self.generate_short_summary(scenario_name)

        # Was Gemini used?
        gemini_used = (
            self.client.is_available()
            and explanation != build_fallback_explanation(summary)
        )

        # 4. Build report dict
        report: dict[str, Any] = {
            "scenario": summary.get("scenario", scenario_name),
            "score": summary.get("score", 0),
            "decision": summary.get("decision", "CONTINUE"),
            "explanation": explanation,
            "short_summary": short_summary,
            "top_signals": summary.get("top_signals", []),
            "correlation_count": summary.get("correlation_count", 0),
            "correlated_sources": summary.get("correlated_sources", []),
            "affected_platforms": summary.get("affected_platforms", []),
            "affected_segments": summary.get("affected_segments", []),
            "affected_users": summary.get("affected_users", 0),
            "score_breakdown": summary.get("score_breakdown", {}),
            "platform_decisions": summary.get("platform_decisions", {}),
            "gemini_used": gemini_used,
        }

        return report
