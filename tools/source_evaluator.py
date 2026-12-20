"""Source quality evaluator for ranking and filtering extracted sources."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

_HIGH_AUTHORITY_SUFFIXES = (".gov", ".edu", ".ac.uk", ".edu.au")
_REPUTABLE_DOMAINS = (
    "wikipedia.org",
    "nature.com",
    "science.org",
    "ieee.org",
    "acm.org",
    "arxiv.org",
    "nih.gov",
    "who.int",
    "mit.edu",
    "stanford.edu",
    "harvard.edu",
    "reuters.com",
    "apnews.com",
    "bbc.com",
    "bbc.co.uk",
    "docs.python.org",
    "github.com",
)


def evaluate_source(source_analysis: dict[str, Any]) -> dict[str, Any]:
    """Score a single analyzed source for credibility and substance."""
    url = source_analysis.get("url", "")
    domain = urlparse(url).netloc.lower()
    relevant = bool(source_analysis.get("relevant", True))
    findings_count = len(source_analysis.get("key_findings", []))
    facts_count = len(source_analysis.get("important_facts", []))
    stats_count = len(source_analysis.get("statistics", []))
    word_count = int(source_analysis.get("word_count", 0))

    score = 0.35
    reasons: list[str] = []

    if domain.endswith(_HIGH_AUTHORITY_SUFFIXES) or any(
        d in domain for d in _REPUTABLE_DOMAINS
    ):
        score += 0.30
        reasons.append("Reputable/institutional domain")
    elif domain.endswith(".org"):
        score += 0.15
        reasons.append("Organization domain")

    if word_count >= 300:
        score += 0.15
        reasons.append("Substantial article length")
    elif word_count < 100:
        score -= 0.10
        reasons.append("Limited text extracted")

    if findings_count >= 2 or facts_count >= 2:
        score += 0.15
        reasons.append("Contains multiple extracted findings")

    if stats_count > 0:
        score += 0.05
        reasons.append("Includes quantitative data")

    if not relevant:
        score = min(score, 0.25)
        reasons.append("Low relevance to research objective")

    score = round(max(0.0, min(1.0, score)), 2)
    if score >= 0.70:
        tier = "High"
    elif score >= 0.45:
        tier = "Medium"
    else:
        tier = "Low"

    enriched = dict(source_analysis)
    enriched["quality_score"] = score
    enriched["quality_tier"] = tier
    enriched["quality_notes"] = "; ".join(reasons) or "Standard web source"
    return enriched


def evaluate_sources(source_analyses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Evaluate and sort analyzed sources from highest to lowest quality."""
    evaluated = [evaluate_source(item) for item in source_analyses]
    evaluated.sort(key=lambda x: x.get("quality_score", 0.0), reverse=True)
    return evaluated
