"""Research Topic Analyzer and Research Planner agents using local Ollama."""

from __future__ import annotations

from typing import Any

from prompts.planner_prompt import (
    PLANNER_SYSTEM_PROMPT,
    TOPIC_ANALYZER_SYSTEM_PROMPT,
    build_planner_prompt,
    build_topic_analyzer_prompt,
)
from utils.helpers import call_ollama_chat, extract_json_from_text


def analyze_research_topic(
    topic: str,
    base_url: str,
    model_name: str,
) -> dict[str, Any]:
    """Analyze the user's research topic to identify core subject and key areas."""
    raw = call_ollama_chat(
        base_url=base_url,
        model_name=model_name,
        system_prompt=TOPIC_ANALYZER_SYSTEM_PROMPT,
        user_prompt=build_topic_analyzer_prompt(topic),
        temperature=0.2,
        json_mode=True,
    )
    parsed = extract_json_from_text(raw)
    if not isinstance(parsed, dict):
        return {
            "core_subject": topic,
            "intent": f"Understand and evaluate {topic}",
            "key_areas": [topic],
            "scope_notes": "Fallback analysis used due to non-JSON model output.",
        }

    key_areas = parsed.get("key_areas")
    if not isinstance(key_areas, list) or not key_areas:
        key_areas = [topic]

    return {
        "core_subject": str(parsed.get("core_subject") or topic).strip(),
        "intent": str(parsed.get("intent") or f"Research {topic}").strip(),
        "key_areas": [str(item).strip() for item in key_areas if str(item).strip()][:5],
        "scope_notes": str(parsed.get("scope_notes") or "").strip(),
    }


def create_research_plan(
    topic: str,
    topic_analysis: dict[str, Any],
    num_queries: int,
    base_url: str,
    model_name: str,
) -> dict[str, Any]:
    """Generate a structured research plan with objectives, questions, and queries."""
    raw = call_ollama_chat(
        base_url=base_url,
        model_name=model_name,
        system_prompt=PLANNER_SYSTEM_PROMPT,
        user_prompt=build_planner_prompt(topic, topic_analysis, num_queries),
        temperature=0.2,
        json_mode=True,
    )
    parsed = extract_json_from_text(raw)
    if not isinstance(parsed, dict):
        return _fallback_plan(topic, num_queries)

    subtopics = _clean_str_list(parsed.get("subtopics"), fallback=[topic])[:5]
    questions = _clean_str_list(
        parsed.get("research_questions"),
        fallback=[f"What are the key facts and developments regarding {topic}?"],
    )[:5]
    queries = _clean_str_list(parsed.get("search_queries"), fallback=[topic])[:num_queries]

    return {
        "main_objective": str(
            parsed.get("main_objective") or f"Conduct structured research on {topic}."
        ).strip(),
        "subtopics": subtopics,
        "research_questions": questions,
        "search_queries": queries,
    }


def _clean_str_list(value: Any, fallback: list[str]) -> list[str]:
    if not isinstance(value, list):
        return fallback
    cleaned = [str(item).strip() for item in value if str(item).strip()]
    return cleaned or fallback


def _fallback_plan(topic: str, num_queries: int) -> dict[str, Any]:
    queries = [topic, f"{topic} overview key facts", f"{topic} recent developments"]
    return {
        "main_objective": f"Investigate and summarize verified information on {topic}.",
        "subtopics": [f"Overview of {topic}", "Key developments and evidence", "Challenges"],
        "research_questions": [
            f"What are the core concepts of {topic}?",
            f"What evidence or statistics exist for {topic}?",
            f"What are the main challenges or limitations related to {topic}?",
        ],
        "search_queries": queries[:num_queries],
    }
