"""Prompts for generating the final structured research report."""

REPORT_SYSTEM_PROMPT = (
    "You are a senior research report writer. Write a clear, objective, well-structured "
    "Markdown research report using ONLY the provided findings and sources. "
    "Strict accuracy rules:\n"
    "1. Never fabricate statistics, quotations, dates, or source URLs.\n"
    "2. Cite source URLs inline near relevant findings using Markdown links [Source Title](URL).\n"
    "3. Distinguish verified facts from analysis and viewpoints.\n"
    "4. Explicitly state when information is unavailable, incomplete, or uncertain.\n"
    "5. Do not include private chain-of-thought."
)


def build_report_prompt(
    topic: str,
    depth: str,
    plan: dict,
    synthesis: dict,
    analyzed_sources: list[dict],
) -> str:
    return f"""Generate a comprehensive Markdown research report for the topic below.

Topic: {topic}
Research Depth: {depth}

Research Plan:
- Main Objective: {plan.get("main_objective", "")}
- Subtopics: {plan.get("subtopics", [])}
- Research Questions: {plan.get("research_questions", [])}

Cross-Source Synthesis:
- Agreements: {synthesis.get("agreements", [])}
- Contradictions: {synthesis.get("contradictions", [])}
- Information Gaps: {synthesis.get("information_gaps", [])}

Analyzed Sources (use ONLY these URLs and findings):
{analyzed_sources}

Required Markdown Sections (use exact headings):
# <Concise Research Title>
## Executive Summary
## Introduction
## Research Objectives
## Key Findings
## Detailed Analysis
## Important Statistics
(Include only statistics explicitly present in the analyzed sources with their source URL. If none were found, state clearly that no verified quantitative statistics were found in the collected sources.)
## Challenges and Limitations
(Include contradictions, source limitations, and remaining information gaps.)
## Conclusion
## References and Source URLs
(List every referenced source as a numbered list with title and clickable URL.)

Write the complete Markdown report now."""
