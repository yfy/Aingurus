"""Gemini prompt templates and fallback explanation generator.

Creates prompts for decision explanations.
Provides fallback templates when Gemini is not available.

Usage:
    from src.ai.prompts import build_decision_prompt, build_fallback_explanation
    prompt = build_decision_prompt(summary_dict)
    fallback = build_fallback_explanation(summary_dict)
"""

from __future__ import annotations


# =============================================================================
# SYSTEM PROMPT
# =============================================================================

SYSTEM_PROMPT: str = (
    "You are a mobile application rollout risk analyst for a major banking app. "
    "You analyze cross-platform signals from Firebase (client performance & crashes), "
    "Instana (backend API health), and Dataroid (user behavioral analytics) to evaluate "
    "staged rollout health.\n\n"
    "CRITICAL: You provide INDEPENDENT assessments for each platform (Android and iOS). "
    "A problem on one platform should NOT affect the other platform's rollout decision.\n\n"
    "Structure your response under these headings:\n"
    "1. Overall Decision Summary (1-2 sentences)\n"
    "2. Platform-Specific Assessment\n"
    "   - Android: [CONTINUE/PAUSE/STOP] (score: X/100) - key findings\n"
    "   - iOS: [CONTINUE/PAUSE/STOP] (score: X/100) - key findings\n"
    "3. Detected Issues (grouped by signal source: Firebase, Instana, Dataroid, Logs)\n"
    "4. Cross-Signal Correlations\n"
    "5. Impact Assessment (affected users, segments, platforms)\n"
    "6. Recommended Actions (platform-specific actions)"
)


# =============================================================================
# FALLBACK TEMPLATES
# =============================================================================

FALLBACK_TEMPLATES: dict[str, str] = {
    "CONTINUE": (
        "v{new_version} rollout analysis complete. "
        "Risk score: {score}/100 — CONTINUE decision.\n\n"
        "All metrics are within baseline values. "
        "No meaningful anomalies or correlations detected. "
        "No significant deviation across platforms or segments.\n\n"
        "{platform_text}\n"
        "Recommendation: Rollout can safely proceed to the next percentage ({next_pct}%). "
        "Standard monitoring procedures are sufficient."
    ),
    "PAUSE": (
        "v{new_version} rollout analysis complete. "
        "Risk score: {score}/100 — PAUSE decision.\n\n"
        "Detected signals:\n{signals_text}\n\n"
        "{correlation_count} correlation(s) detected "
        "({correlated_sources} sources). "
        "Affected segments: {segments}. "
        "Estimated affected users: {affected_users}.\n\n"
        "{platform_text}\n"
        "Recommendation: Rollout should be paused and the degradation in "
        "{primary_signal} should be investigated. "
        "Detailed analysis is recommended especially in {segments} segments."
    ),
    "STOP": (
        "v{new_version} rollout analysis complete. "
        "Risk score: {score}/100 — STOP decision.\n\n"
        "Critical signals detected:\n{signals_text}\n\n"
        "{correlation_count} correlation(s) detected "
        "({correlated_sources} sources). "
        "Simultaneous degradation observed. "
        "Affected segments: {segments}. "
        "Estimated affected users: {affected_users}.\n\n"
        "{platform_text}\n"
        "Recommendation: Rollout should be immediately rolled back to v{old_version}. "
        "Severe performance and stability issues detected. "
        "An emergency hotfix should be planned."
    ),
}

# Short summary fallback template (for Teams messages)
SHORT_SUMMARY_TEMPLATE: str = (
    "v{new_version} rollout received {decision} decision. "
    "Risk: {score}/100. "
    "Affected users: ~{affected_users}."
)


# =============================================================================
# PROMPT BUILDING FUNCTIONS
# =============================================================================


def build_decision_prompt(summary: dict) -> str:
    """Build a detailed decision explanation prompt for Gemini.

    Converts the summary dict from the pipeline into a readable prompt text.
    Gemini uses this prompt to generate a detailed explanation.

    Args:
        summary: Analysis summary dict from get_summary().
            Expected keys: score, decision, top_signals, correlation_count,
            correlated_sources, affected_platforms, affected_segments,
            affected_users, score_breakdown, platform_decisions.

    Returns:
        Prompt text to be sent to Gemini.
    """
    # Signals text
    signals_lines: list[str] = []
    for sig in summary.get("top_signals", []):
        line = (
            f"  - [{sig.get('source', 'N/A')}] "
            f"{sig.get('metric', 'N/A')}: "
            f"{sig.get('change', 'N/A')} "
            f"(Segment: {sig.get('segment', 'all')}, "
            f"Severity: {sig.get('severity', 'N/A')})"
        )
        signals_lines.append(line)
    signals_text = "\n".join(signals_lines) if signals_lines else "  - No anomalies detected."

    # Score breakdown
    breakdown = summary.get("score_breakdown", {})
    breakdown_text = (
        f"  - Raw score: {breakdown.get('raw_score', 'N/A')}\n"
        f"  - After boost: {breakdown.get('boosted_score', 'N/A')}\n"
        f"  - Final score: {breakdown.get('final_score', 'N/A')}\n"
        f"  - Total signal count: {breakdown.get('signal_count', 'N/A')}"
    )

    # Platform decisions section
    platform_decisions = summary.get("platform_decisions", {})
    platform_text = ""
    if platform_decisions:
        platform_lines = ["### Platform Decisions"]
        for plat_name, plat_data in platform_decisions.items():
            if isinstance(plat_data, dict):
                pd_decision = plat_data.get("decision", "CONTINUE")
                pd_score = plat_data.get("score", 0)
                pd_rec = plat_data.get("recommendation", "")
            else:
                pd_decision = "CONTINUE"
                pd_score = 0
                pd_rec = ""
            platform_lines.append(
                f"  - {plat_name.upper()}: {pd_decision} (score: {pd_score}/100) - {pd_rec}"
            )
        platform_text = "\n".join(platform_lines) + "\n\n"

    prompt = (
        "Evaluate the following rollout analysis results and write "
        "a detailed explanation report.\n\n"
        f"## Analysis Results\n\n"
        f"**Scenario:** {summary.get('scenario', 'N/A')}\n"
        f"**Risk Score:** {summary.get('score', 'N/A')}/100\n"
        f"**Decision:** {summary.get('decision', 'N/A')}\n\n"
        f"**Affected Platforms:** "
        f"{', '.join(summary.get('affected_platforms', [])) or 'None'}\n"
        f"**Affected Segments:** "
        f"{', '.join(summary.get('affected_segments', [])) or 'None'}\n"
        f"**Estimated Affected Users:** "
        f"{summary.get('affected_users', 0):,}\n\n"
        f"### Top Signals\n{signals_text}\n\n"
        f"### Correlations\n"
        f"  - Total correlation count: {summary.get('correlation_count', 0)}\n"
        f"  - Correlated sources: "
        f"{', '.join(summary.get('correlated_sources', [])) or 'None'}\n\n"
        f"{platform_text}"
        f"### Score Breakdown\n{breakdown_text}\n\n"
        "---\n"
        "Based on the data above:\n"
        "1. Explain the reasons for the decision.\n"
        "2. Interpret the most critical signals.\n"
        "3. Explain what the correlations mean.\n"
        "4. Assess the affected user segments.\n"
        "5. Provide concrete recommendations."
    )

    return prompt


def build_teams_message_prompt(summary: dict) -> str:
    """Build a short summary prompt for Teams notification.

    Asks Gemini for a 2-3 sentence brief summary.

    Args:
        summary: Analysis summary dict from get_summary().

    Returns:
        Short summary prompt text to be sent to Gemini.
    """
    prompt = (
        "Summarize the following rollout analysis results in 2-3 sentences. "
        "Write in English. Be brief and clear.\n\n"
        f"Risk Score: {summary.get('score', 'N/A')}/100\n"
        f"Decision: {summary.get('decision', 'N/A')}\n"
        f"Affected Users: ~{summary.get('affected_users', 0):,}\n"
        f"Affected Segments: "
        f"{', '.join(summary.get('affected_segments', [])) or 'None'}\n"
        f"Correlation Count: {summary.get('correlation_count', 0)}\n"
    )

    # Most critical signal
    top_signals = summary.get("top_signals", [])
    if top_signals:
        sig = top_signals[0]
        prompt += (
            f"Most Critical Signal: [{sig.get('source', '')}] "
            f"{sig.get('metric', '')}: {sig.get('change', '')}\n"
        )

    return prompt


def build_fallback_explanation(summary: dict) -> str:
    """Generate a fallback explanation when Gemini is not available.

    Selects the appropriate template from FALLBACK_TEMPLATES based on
    the decision type and fills placeholders with values from the summary dict.

    Args:
        summary: Analysis summary dict from get_summary().

    Returns:
        Fallback explanation text.
    """
    decision = summary.get("decision", "CONTINUE")
    template = FALLBACK_TEMPLATES.get(decision, FALLBACK_TEMPLATES["CONTINUE"])

    # Build signals text
    signals_lines: list[str] = []
    for sig in summary.get("top_signals", []):
        line = (
            f"  - [{sig.get('source', 'N/A')}] "
            f"{sig.get('metric', 'N/A')}: "
            f"{sig.get('change', 'N/A')} "
            f"(Segment: {sig.get('segment', 'all')})"
        )
        signals_lines.append(line)
    signals_text = "\n".join(signals_lines) if signals_lines else "  - No anomalies detected."

    # Primary signal (first signal)
    top_signals = summary.get("top_signals", [])
    primary_signal = top_signals[0].get("metric", "N/A") if top_signals else "N/A"

    # Build platform text from platform_decisions
    platform_decisions = summary.get("platform_decisions", {})
    if platform_decisions:
        lines = ["Platform Status:"]
        for plat_name, plat_data in platform_decisions.items():
            pd_decision = plat_data.get("decision", "CONTINUE") if isinstance(plat_data, dict) else "CONTINUE"
            pd_score = plat_data.get("score", 0) if isinstance(plat_data, dict) else 0
            pd_rec = plat_data.get("recommendation", "") if isinstance(plat_data, dict) else ""
            emoji = "\U0001f916" if plat_name == "android" else "\U0001f34e"
            lines.append(f"- {emoji} {plat_name.capitalize()}: {pd_decision} (score: {pd_score}/100) \u2014 {pd_rec}")
        platform_text = "\n".join(lines) + "\n"
    else:
        platform_text = ""

    # Placeholder values
    values: dict[str, str] = {
        "score": str(summary.get("score", 0)),
        "decision": decision,
        "new_version": "12.3.2",
        "old_version": "12.3.1",
        "next_pct": "25",
        "signals_text": signals_text,
        "correlation_count": str(summary.get("correlation_count", 0)),
        "correlated_sources": ", ".join(
            summary.get("correlated_sources", [])
        ) or "none",
        "affected_users": f"{summary.get('affected_users', 0):,}",
        "segments": ", ".join(
            summary.get("affected_segments", [])
        ) or "none",
        "primary_signal": primary_signal,
        "platform_text": platform_text,
    }

    # Fill template placeholders
    result = template
    for key, value in values.items():
        result = result.replace(f"{{{key}}}", value)

    return result


def build_fallback_short_summary(summary: dict) -> str:
    """Generate a short summary fallback text when Gemini is not available.

    Used for Teams notifications.

    Args:
        summary: Analysis summary dict from get_summary().

    Returns:
        Short summary text.
    """
    values: dict[str, str] = {
        "new_version": "12.3.2",
        "decision": summary.get("decision", "CONTINUE"),
        "score": str(summary.get("score", 0)),
        "affected_users": f"{summary.get('affected_users', 0):,}",
    }

    result = SHORT_SUMMARY_TEMPLATE
    for key, value in values.items():
        result = result.replace(f"{{{key}}}", value)

    return result
