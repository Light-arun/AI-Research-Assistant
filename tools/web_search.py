"""Lightweight DuckDuckGo web search tool with deduplication and error handling."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse, urlunparse

from ddgs import DDGS

from utils.helpers import check_internet_connection

_SKIP_EXTENSIONS = (
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".zip",
    ".rar",
    ".exe",
    ".dmg",
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".svg",
    ".mp4",
    ".mp3",
)


def normalize_url(url: str) -> str:
    """Normalize a URL for deduplication (strip fragment and trailing slash)."""
    parsed = urlparse(url.strip())
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", parsed.query, ""))


def _is_usable_url(url: str) -> bool:
    if not url or not url.startswith(("http://", "https://")):
        return False
    lower_path = urlparse(url).path.lower()
    return not lower_path.endswith(_SKIP_EXTENSIONS)


def search_web(
    queries: list[str],
    max_sources: int = 5,
    existing_urls: set[str] | None = None,
) -> dict[str, Any]:
    """Search DuckDuckGo for the given queries and return deduplicated URLs.

    Returns a dict with:
    - "results": list of {"title", "url", "snippet", "query"}
    - "error": optional error message if search failed or internet is unavailable
    """
    if not queries:
        return {"results": [], "error": "No search queries were provided."}

    if not check_internet_connection():
        return {
            "results": [],
            "error": (
                "No internet connection detected. Web search requires an active internet "
                "connection, though local Ollama inference remains available."
            ),
        }

    seen = set(existing_urls or set())
    collected: list[dict[str, str]] = []
    errors: list[str] = []

    try:
        with DDGS() as ddgs:
            for query in queries:
                if len(collected) >= max_sources:
                    break
                clean_query = query.strip()
                if not clean_query:
                    continue
                try:
                    raw_results = ddgs.text(clean_query, max_results=max_sources)
                    for item in raw_results or []:
                        url = item.get("href") or item.get("link") or item.get("url") or ""
                        if not _is_usable_url(url):
                            continue
                        norm = normalize_url(url)
                        if norm in seen:
                            continue
                        seen.add(norm)
                        collected.append(
                            {
                                "title": (item.get("title") or url).strip(),
                                "url": url.strip(),
                                "snippet": (item.get("body") or item.get("snippet") or "").strip(),
                                "query": clean_query,
                            }
                        )
                        if len(collected) >= max_sources:
                            break
                except Exception as exc:
                    errors.append(f"Query '{clean_query}' failed: {exc}")
    except Exception as exc:
        return {
            "results": [],
            "error": f"DuckDuckGo search failed: {exc}",
        }

    if not collected and errors:
        return {"results": [], "error": "; ".join(errors)}

    return {"results": collected, "error": ""}
