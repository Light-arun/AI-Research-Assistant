"""Information Analyzer and Cross-Source Synthesis agents."""

from __future__ import annotations

from typing import Any

from prompts.analyzer_prompt import (
    ANALYZER_SYSTEM_PROMPT,
    SYNTHESIS_SYSTEM_PROMPT,
    build_source_analysis_prompt,
    build_synthesis_prompt,
)
from utils.helpers import call_ollama_chat, extract_json_from_text


def analyze_single_source(
    topic: str,
    objective: str,
    source: dict[str, Any],
    base_url: str,
    model_name: str,
) -> dict[str, Any]:
    """Analyze a single extracted webpage individually to keep memory usage low."""
    url = source.get("url", "")
    title = source.get("title") or url
    content = source.get("content", "")
    word_count = len(content.split())

    raw = call_ollama_chat(
        base_url=base_url,
        model_name=model_name,
        system_prompt=ANALYZER_SYSTEM_PROMPT,
        user_prompt=build_source_analysis_prompt(
            topic=topic,
            objective=objective,
            source_title=title,
            source_url=url,
            content=content,
        ),
        temperature=0.1,
        json_mode=True,
    )
    parsed = extract_json_from_text(raw)
    if not isinstance(parsed, dict):
        return {
            "url": url,
            "title": title,
            "word_count": word_count,
            "relevant": True,
            "key_findings": [source.get("snippet", "Content extracted; structured parsing fell back.")],
            "important_facts": [],
            "statistics": [],
            "viewpoints": [],
            "limitations": "Model returned non-JSON analysis for this source.",
        }

    return {
        "url": url,
        "title": title,
        "word_count": word_count,
        "relevant": bool(parsed.get("relevant", True)),
        "key_findings": _to_str_list(parsed.get("key_findings"))[:5],
        "important_facts": _to_str_list(parsed.get("important_facts"))[:5],
        "statistics": _to_str_list(parsed.get("statistics"))[:5],
        "viewpoints": _to_str_list(parsed.get("viewpoints"))[:4],
        "limitations": str(parsed.get("limitations") or "").strip(),
    }


def synthesize_findings(
    topic: str,
    objective: str,
    research_questions: list[str],
    source_analyses: list[dict[str, Any]],
    can_iterate: bool,
    base_url: str,
    model_name: str,
) -> dict[str, Any]:
    """Synthesize analyzed sources and determine if a follow-up search is needed."""
    if not source_analyses:
        return {
            "agreements": [],
            "contradictions": [],
            "information_gaps": ["No readable source content could be extracted."],
            "needs_more_info": can_iterate,
            "refined_query": f"{topic} overview" if can_iterate else "",
        }

    compact_analyses = [
        {
            "title": s.get("title"),
            "url": s.get("url"),
            "key_findings": s.get("key_findings", []),
            "important_facts": s.get("important_facts", []),
            "statistics": s.get("statistics", []),
            "viewpoints": s.get("viewpoints", []),
        }
        for s in source_analyses
    ]

    raw = call_ollama_chat(
        base_url=base_url,
        model_name=model_name,
        system_prompt=SYNTHESIS_SYSTEM_PROMPT,
        user_prompt=build_synthesis_prompt(
            topic=topic,
            objective=objective,
            research_questions=research_questions,
            source_analyses=compact_analyses,
            can_iterate=can_iterate,
        ),
        temperature=0.2,
        json_mode=True,
    )
    parsed = extract_json_from_text(raw)
    if not isinstance(parsed, dict):
        return {
            "agreements": [],
            "contradictions": [],
            "information_gaps": [],
            "needs_more_info": False,
            "refined_query": "",
        }

    needs_more = bool(parsed.get("needs_more_info", False)) and can_iterate
    refined_query = str(parsed.get("refined_query") or "").strip() if needs_more else ""
    if needs_more and not refined_query:
        needs_more = False

    return {
        "agreements": _to_str_list(parsed.get("agreements"))[:6],
        "contradictions": _to_str_list(parsed.get("contradictions"))[:5],
        "information_gaps": _to_str_list(parsed.get("information_gaps"))[:5],
        "needs_more_info": needs_more,
        "refined_query": refined_query,
    }


def _to_str_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]
