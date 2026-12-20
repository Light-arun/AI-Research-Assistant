"""Report Generator agent that produces structured Markdown reports with citations."""

from __future__ import annotations

from typing import Any

from prompts.report_prompt import REPORT_SYSTEM_PROMPT, build_report_prompt
from utils.helpers import call_ollama_chat


def generate_research_report(
    topic: str,
    depth: str,
    plan: dict[str, Any],
    synthesis: dict[str, Any],
    evaluated_sources: list[dict[str, Any]],
    base_url: str,
    model_name: str,
) -> tuple[str, str]:
    """Generate the final structured Markdown report and a short executive summary.

    Returns (report_markdown, executive_summary).
    """
    if not evaluated_sources:
        fallback_md = _build_no_sources_report(topic, depth, plan, synthesis)
        return fallback_md, "No accessible web sources were retrieved for this topic."

    compact_sources = [
        {
            "title": s.get("title"),
            "url": s.get("url"),
            "quality_tier": s.get("quality_tier", "Medium"),
            "key_findings": s.get("key_findings", []),
            "important_facts": s.get("important_facts", []),
            "statistics": s.get("statistics", []),
            "viewpoints": s.get("viewpoints", []),
            "limitations": s.get("limitations", ""),
        }
        for s in evaluated_sources
    ]

    report_md = call_ollama_chat(
        base_url=base_url,
        model_name=model_name,
        system_prompt=REPORT_SYSTEM_PROMPT,
        user_prompt=build_report_prompt(
            topic=topic,
            depth=depth,
            plan=plan,
            synthesis=synthesis,
            analyzed_sources=compact_sources,
        ),
        temperature=0.3,
        json_mode=False,
    )

    if not report_md or len(report_md.strip()) < 100:
        report_md = _build_fallback_report(topic, depth, plan, synthesis, evaluated_sources)

    summary = _extract_executive_summary(report_md, topic)
    return report_md, summary


def _extract_executive_summary(report_md: str, topic: str) -> str:
    lines = report_md.splitlines()
    capture = False
    summary_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.lower().startswith("## executive summary"):
            capture = True
            continue
        if capture and stripped.startswith("## "):
            break
        if capture and stripped:
            summary_lines.append(stripped)
    summary = " ".join(summary_lines).strip()
    if not summary:
        summary = f"Structured research report generated for: {topic}."
    return summary[:400]


def _build_no_sources_report(
    topic: str,
    depth: str,
    plan: dict[str, Any],
    synthesis: dict[str, Any],
) -> str:
    gaps = synthesis.get("information_gaps") or ["No accessible web sources were found."]
    gaps_md = "\n".join(f"- {g}" for g in gaps)
    return f"""# Research Report: {topic}

## Executive Summary
No accessible web sources were retrieved for **{topic}** during this {depth} session. As a result, factual claims could not be verified against external sources.

## Introduction
This report documents the research attempt on **{topic}**.

## Research Objectives
- {plan.get("main_objective", f"Investigate {topic}.")}

## Key Findings
No verified findings could be extracted because no readable webpages were retrieved.

## Detailed Analysis
Information could not be analyzed due to unavailable or inaccessible web search results.

## Important Statistics
No verified quantitative statistics were found because no sources were retrieved.

## Challenges and Limitations
{gaps_md}

## Conclusion
Please verify your internet connection or try broader search terms and run the research again.

## References and Source URLs
No sources retrieved.
"""


def _build_fallback_report(
    topic: str,
    depth: str,
    plan: dict[str, Any],
    synthesis: dict[str, Any],
    sources: list[dict[str, Any]],
) -> str:
    findings_lines: list[str] = []
    stats_lines: list[str] = []
    refs_lines: list[str] = []

    for idx, src in enumerate(sources, start=1):
        title = src.get("title") or src.get("url")
        url = src.get("url", "")
        refs_lines.append(f"{idx}. [{title}]({url}) (Quality: {src.get('quality_tier', 'Medium')})")
        for f in src.get("key_findings", []):
            findings_lines.append(f"- {f} ([{title}]({url}))")
        for st in src.get("statistics", []):
            stats_lines.append(f"- {st} ([{title}]({url}))")

    findings_md = "\n".join(findings_lines) or "- Limited findings extracted from collected sources."
    stats_md = (
        "\n".join(stats_lines)
        or "No verified quantitative statistics were found in the collected sources."
    )
    gaps_md = "\n".join(f"- {g}" for g in synthesis.get("information_gaps", [])) or "- None noted."
    refs_md = "\n".join(refs_lines) or "No sources available."

    return f"""# Research Report: {topic}

## Executive Summary
This {depth} report synthesizes findings from {len(sources)} web source(s) on **{topic}**.

## Introduction
Research was conducted locally using Ollama and DuckDuckGo web search.

## Research Objectives
{plan.get("main_objective", f"Investigate {topic}.")}

## Key Findings
{findings_md}

## Detailed Analysis
Findings were extracted individually from each retrieved webpage and evaluated for relevance and source quality.

## Important Statistics
{stats_md}

## Challenges and Limitations
{gaps_md}

## Conclusion
Further targeted research may be warranted if additional primary sources are required.

## References and Source URLs
{refs_md}
"""
