"""Gemini API client.

Communicates with the Gemini model via the Google Generative AI SDK.
Provides graceful fallback when the SDK is not installed or the API key is invalid.

Usage:
    client = GeminiClient()
    if client.is_available():
        response = client.generate("Hello!")
    else:
        print("Gemini not available, using fallback.")
"""

from __future__ import annotations

import json
import logging
from typing import Any

from ..utils.config import config

logger = logging.getLogger(__name__)


class GeminiClient:
    """Gemini API client. Provides fallback when SDK is missing or key is invalid.

    Attributes:
        available: Whether Gemini API is available.
        model: Gemini model instance (when available=True).
    """

    def __init__(self) -> None:
        """Create the Gemini client.

        Runs with available=False if SDK cannot be imported
        or the API key is invalid.
        """
        self.available: bool = False
        self.model: Any = None
        self._genai: Any = None

        # SDK import check
        try:
            import google.generativeai as genai

            self._genai = genai
        except ImportError:
            logger.warning(
                "google-generativeai package is not installed. "
                "Gemini API will not be used, falling back to templates."
            )
            return

        # API key check
        api_key = config.GEMINI_API_KEY
        if not api_key or "dummy" in api_key.lower():
            logger.warning(
                "Valid GEMINI_API_KEY not found. "
                "Gemini API will not be used, falling back to templates."
            )
            return

        # Successful configuration
        try:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel("gemini-2.0-flash")
            self.available = True
            logger.info("Gemini API configured successfully.")
        except Exception as exc:
            logger.error("Gemini API configuration error: %s", exc)
            self.available = False

    def generate(
        self, prompt: str, system_instruction: str | None = None
    ) -> str:
        """Send a prompt to the Gemini model and get a response.

        Returns a fallback string if the API is unavailable or an error occurs.

        Args:
            prompt: The user's prompt text.
            system_instruction: Optional system instruction.

        Returns:
            Gemini's response or fallback message.
        """
        if not self.available or self.model is None:
            return self._fallback_response()

        try:
            # Recreate model if system instruction is provided
            if system_instruction:
                model = self._genai.GenerativeModel(
                    "gemini-2.0-flash",
                    system_instruction=system_instruction,
                )
            else:
                model = self.model

            response = model.generate_content(prompt)
            return response.text
        except Exception as exc:
            logger.error("Gemini API call error: %s", exc)
            return self._fallback_response()

    def generate_json(
        self, prompt: str, system_instruction: str | None = None
    ) -> dict[str, Any] | None:
        """Get a JSON response from Gemini.

        Appends JSON format instructions to the prompt and parses the response.
        Returns None if parsing fails.

        Args:
            prompt: The user's prompt text.
            system_instruction: Optional system instruction.

        Returns:
            Parsed JSON dict or None.
        """
        json_prompt = (
            f"{prompt}\n\n"
            "IMPORTANT: Respond only with valid JSON. "
            "Do not add other explanations. Do not use markdown code blocks."
        )

        raw = self.generate(json_prompt, system_instruction)

        # Fallback check
        if raw == self._fallback_response():
            return None

        # JSON parse
        try:
            # Markdown code block cleanup
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                lines = cleaned.split("\n")
                # Remove first and last lines
                lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                cleaned = "\n".join(lines)

            return json.loads(cleaned)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Gemini JSON parse error: %s", exc)
            return None

    def is_available(self) -> bool:
        """Check if Gemini API is available.

        Returns:
            True if Gemini API is ready.
        """
        return self.available

    def test_connection(self) -> dict[str, Any]:
        """Test the Gemini API connection.

        Sends a short prompt to check whether the API is working.

        Returns:
            Test result dict: success, message, and optional response.
        """
        if not self.available:
            return {
                "success": False,
                "message": "Gemini API not available.",
                "available": False,
            }

        try:
            response = self.generate("Hello, this is a test message.")
            return {
                "success": True,
                "message": "Gemini API connection successful.",
                "available": True,
                "response_preview": response[:100] if response else "",
            }
        except Exception as exc:
            return {
                "success": False,
                "message": f"Gemini API test error: {exc}",
                "available": True,
            }

    @staticmethod
    def _fallback_response() -> str:
        """Default message returned when Gemini is unavailable.

        Returns:
            Fallback message string.
        """
        return (
            "[Gemini API not available. "
            "Using auto-generated fallback explanation.]"
        )
