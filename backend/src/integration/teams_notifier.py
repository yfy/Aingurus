"""Microsoft Teams notification sender.

Sends rollout analysis reports in Adaptive Card format
via Teams Incoming Webhook.
Provides graceful fallback when httpx is not installed or webhook URL is invalid.

Usage:
    from src.integration.teams_notifier import TeamsNotifier
    notifier = TeamsNotifier()
    result = notifier.send_notification(report_dict)
"""

from __future__ import annotations

import json
import logging
from typing import Any

from ..utils.config import config

logger = logging.getLogger(__name__)


# Decision color codes (Teams Adaptive Card)
DECISION_COLORS: dict[str, str] = {
    "CONTINUE": "Good",       # Green
    "PAUSE": "Warning",       # Yellow
    "STOP": "Attention",      # Red
}

# Decision emoji
DECISION_EMOJI: dict[str, str] = {
    "CONTINUE": "\u2705",
    "PAUSE": "\u26a0\ufe0f",
    "STOP": "\U0001f6d1",
}


class TeamsNotifier:
    """Microsoft Teams notification sender.

    Sets available=False when webhook URL is invalid or httpx is not installed.

    Attributes:
        available: Whether Teams notifications can be sent.
        webhook_url: Teams Incoming Webhook URL.
    """

    def __init__(self, webhook_url: str | None = None) -> None:
        """Create the Teams notification sender.

        Args:
            webhook_url: Optional webhook URL. Taken from config if None.
        """
        self.available: bool = False
        self.webhook_url: str = webhook_url or config.TEAMS_WEBHOOK_URL
        self._httpx: Any = None

        # URL check
        if not self.webhook_url or "dummy" in self.webhook_url.lower():
            logger.warning(
                "Valid TEAMS_WEBHOOK_URL not found. "
                "Teams notifications are disabled."
            )
            return

        # httpx import check
        try:
            import httpx

            self._httpx = httpx
        except ImportError:
            logger.warning(
                "httpx package is not installed. "
                "Teams notifications are disabled."
            )
            return

        self.available = True
        logger.info("Teams Notifier configured successfully.")

    def _build_adaptive_card(self, report: dict[str, Any]) -> dict[str, Any]:
        """Build the Teams Adaptive Card JSON.

        Converts report information into a visually rich Teams message.

        Args:
            report: Report dict from generate_full_report().

        Returns:
            Teams Adaptive Card JSON dict.
        """
        decision = report.get("decision", "CONTINUE")
        score = report.get("score", 0)
        color = DECISION_COLORS.get(decision, "Default")
        emoji = DECISION_EMOJI.get(decision, "")

        # Signals text
        signal_items: list[dict[str, Any]] = []
        for sig in report.get("top_signals", [])[:5]:
            signal_items.append(
                {
                    "type": "TextBlock",
                    "text": (
                        f"\u2022 [{sig.get('source', '')}] "
                        f"{sig.get('metric', '')}: "
                        f"{sig.get('change', '')} "
                        f"({sig.get('segment', 'all')})"
                    ),
                    "size": "Small",
                    "wrap": True,
                }
            )

        # If no signals
        if not signal_items:
            signal_items.append(
                {
                    "type": "TextBlock",
                    "text": "No meaningful anomalies detected.",
                    "size": "Small",
                    "isSubtle": True,
                }
            )

        # Adaptive Card body
        body: list[dict[str, Any]] = [
            # Header
            {
                "type": "TextBlock",
                "text": f"{emoji} Rollout Analysis Report",
                "weight": "Bolder",
                "size": "Large",
                "wrap": True,
            },
            # Decision badge
            {
                "type": "TextBlock",
                "text": f"Decision: **{decision}**",
                "color": color,
                "weight": "Bolder",
                "size": "Medium",
            },
            # General information
            {
                "type": "FactSet",
                "facts": [
                    {
                        "title": "Scenario",
                        "value": report.get("scenario", "N/A"),
                    },
                    {
                        "title": "Risk Score",
                        "value": f"{score}/100",
                    },
                    {
                        "title": "Affected Platforms",
                        "value": ", ".join(
                            report.get("affected_platforms", [])
                        ) or "none",
                    },
                    {
                        "title": "Affected Segments",
                        "value": ", ".join(
                            report.get("affected_segments", [])
                        ) or "none",
                    },
                    {
                        "title": "Affected Users",
                        "value": f"~{report.get('affected_users', 0):,}",
                    },
                    {
                        "title": "Correlations",
                        "value": (
                            f"{report.get('correlation_count', 0)} "
                            f"({', '.join(report.get('correlated_sources', [])) or 'none'})"
                        ),
                    },
                ],
            },
            # Signals header
            {
                "type": "TextBlock",
                "text": "**Top Signals**",
                "spacing": "Medium",
                "wrap": True,
            },
        ]

        # Add signals
        body.extend(signal_items)

        # Platform status section
        platform_decisions = report.get("platform_decisions", {})
        if platform_decisions:
            plat_columns = []
            for plat_name, plat_data in platform_decisions.items():
                pd_decision = plat_data.get("decision", "CONTINUE") if isinstance(plat_data, dict) else "CONTINUE"
                pd_score = plat_data.get("score", 0) if isinstance(plat_data, dict) else 0
                plat_color = DECISION_COLORS.get(pd_decision, "Default")
                plat_emoji = "\U0001f916" if plat_name == "android" else "\U0001f34e"
                status_text = "Rollout halted" if pd_decision == "STOP" else ("Rollout paused" if pd_decision == "PAUSE" else "Rollout active")
                plat_columns.append({
                    "type": "Column",
                    "width": "stretch",
                    "items": [
                        {"type": "TextBlock", "text": f"{plat_emoji} {plat_name.capitalize()}", "weight": "Bolder", "size": "Small"},
                        {"type": "TextBlock", "text": f"{pd_decision} ({pd_score}/100)", "color": plat_color, "size": "Small"},
                        {"type": "TextBlock", "text": status_text, "size": "Small", "isSubtle": True},
                    ],
                })
            body.append({"type": "TextBlock", "text": "**Platform Status**", "spacing": "Medium", "wrap": True})
            body.append({"type": "ColumnSet", "columns": plat_columns})

        # AI explanation
        explanation = report.get("explanation", "")
        if explanation:
            # Truncate long explanations (Teams limit)
            if len(explanation) > 500:
                explanation = explanation[:497] + "..."

            body.append(
                {
                    "type": "TextBlock",
                    "text": "**AI Analysis**",
                    "spacing": "Medium",
                    "wrap": True,
                }
            )
            body.append(
                {
                    "type": "TextBlock",
                    "text": explanation,
                    "wrap": True,
                    "size": "Small",
                }
            )

        # Adaptive Card wrapper
        card: dict[str, Any] = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": None,
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": body,
                    },
                }
            ],
        }

        return card

    def send_notification(
        self, report: dict[str, Any]
    ) -> dict[str, Any]:
        """Send a notification to Teams.

        Returns a failure dict without raising an error when available=False.

        Args:
            report: Report dict from generate_full_report().

        Returns:
            Result dict:
                - success: bool
                - reason: str (on failure)
                - status_code: int (on success)
        """
        if not self.available:
            reason = self._get_unavailable_reason()
            logger.warning("Teams notification could not be sent: %s", reason)
            return {"success": False, "reason": reason}

        # Build Adaptive Card
        card = self._build_adaptive_card(report)

        # Print card in debug mode
        if config.DEBUG:
            logger.debug(
                "Teams Adaptive Card:\n%s",
                json.dumps(card, indent=2, ensure_ascii=False),
            )

        # Send HTTP POST
        try:
            response = self._httpx.post(
                self.webhook_url,
                json=card,
                timeout=10.0,
            )
            if response.status_code == 200:
                logger.info("Teams notification sent successfully.")
                return {
                    "success": True,
                    "status_code": response.status_code,
                }
            else:
                logger.error(
                    "Teams notification failed: HTTP %d — %s",
                    response.status_code,
                    response.text[:200],
                )
                return {
                    "success": False,
                    "reason": (
                        f"HTTP {response.status_code}: "
                        f"{response.text[:200]}"
                    ),
                    "status_code": response.status_code,
                }
        except Exception as exc:
            logger.error("Teams notification sending error: %s", exc)
            return {
                "success": False,
                "reason": f"Connection error: {exc}",
            }

    def is_available(self) -> bool:
        """Check if Teams notifications can be sent.

        Returns:
            True if webhook is ready.
        """
        return self.available

    def test_connection(self) -> dict[str, Any]:
        """Test the Teams webhook connection.

        Returns:
            Test result dict.
        """
        if not self.available:
            return {
                "success": False,
                "message": self._get_unavailable_reason(),
                "available": False,
            }

        # Send a simple test message
        test_card: dict[str, Any] = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": None,
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": "AINGurus - Teams connection test successful!",
                                "weight": "Bolder",
                            }
                        ],
                    },
                }
            ],
        }

        try:
            response = self._httpx.post(
                self.webhook_url,
                json=test_card,
                timeout=10.0,
            )
            return {
                "success": response.status_code == 200,
                "message": (
                    "Connection successful."
                    if response.status_code == 200
                    else f"HTTP {response.status_code}"
                ),
                "available": True,
                "status_code": response.status_code,
            }
        except Exception as exc:
            return {
                "success": False,
                "message": f"Connection error: {exc}",
                "available": True,
            }

    def _get_unavailable_reason(self) -> str:
        """Return the reason why notifications are unavailable.

        Returns:
            Explanation string.
        """
        if not self.webhook_url or "dummy" in self.webhook_url.lower():
            return (
                "Teams webhook URL is not configured. "
                "Set the TEAMS_WEBHOOK_URL environment variable."
            )
        if self._httpx is None:
            return (
                "httpx package is not installed. "
                "Install it with 'pip install httpx'."
            )
        return "Unknown reason."
