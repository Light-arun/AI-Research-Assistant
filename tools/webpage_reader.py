"""Lightweight webpage content extractor using requests and BeautifulSoup."""

from __future__ import annotations

from typing import Any

import requests
from bs4 import BeautifulSoup

from utils.helpers import sanitize_untrusted_text

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

_MAX_DOWNLOAD_BYTES = 512 * 1024  # 512 KB cap per webpage for low RAM usage
_UNWANTED_TAGS = [
    "script",
    "style",
    "noscript",
    "header",
    "footer",
    "nav",
    "aside",
    "form",
    "svg",
    "iframe",
    "button",
    "input",
]


def read_webpage(
    url: str,
    timeout: int = 12,
    max_chars: int = 8000,
) -> dict[str, Any]:
    """Fetch a single webpage and extract clean, sanitized readable text."""
    try:
        with requests.get(url, headers=_HEADERS, timeout=timeout, stream=True) as resp:
            resp.raise_for_status()
            content_type = (resp.headers.get("Content-Type") or "").lower()
            if content_type and not any(
                t in content_type for t in ("text/html", "application/xhtml+xml", "text/plain")
            ):
                return {
                    "url": url,
                    "title": "",
                    "content": "",
                    "success": False,
                    "error": f"Unsupported content type: {content_type}",
                }

            chunks: list[bytes] = []
            total_bytes = 0
            for chunk in resp.iter_content(chunk_size=16384):
                if not chunk:
                    continue
                chunks.append(chunk)
                total_bytes += len(chunk)
                if total_bytes >= _MAX_DOWNLOAD_BYTES:
                    break

            encoding = resp.encoding or resp.apparent_encoding or "utf-8"
            raw_html = b"".join(chunks).decode(encoding, errors="replace")
    except requests.RequestException as exc:
        return {
            "url": url,
            "title": "",
            "content": "",
            "success": False,
            "error": f"Could not access webpage: {exc}",
        }
    except Exception as exc:
        return {
            "url": url,
            "title": "",
            "content": "",
            "success": False,
            "error": f"Unexpected error reading webpage: {exc}",
        }

    soup = BeautifulSoup(raw_html, "html.parser")
    page_title = ""
    if soup.title and soup.title.string:
        page_title = soup.title.string.strip()

    for tag in soup(_UNWANTED_TAGS):
        tag.decompose()

    main_container = soup.find("article") or soup.find("main") or soup.body or soup
    text_parts: list[str] = []
    for elem in main_container.find_all(["h1", "h2", "h3", "p", "li"]):
        text = elem.get_text(" ", strip=True)
        if len(text) >= 20:
            text_parts.append(text)

    if not text_parts:
        raw_text = main_container.get_text("\n", strip=True)
    else:
        raw_text = "\n\n".join(text_parts)

    sanitized = sanitize_untrusted_text(raw_text, max_chars=max_chars)
    if len(sanitized) < 80:
        return {
            "url": url,
            "title": page_title,
            "content": "",
            "success": False,
            "error": "Extracted webpage content was too short or empty.",
        }

    return {
        "url": url,
        "title": page_title,
        "content": sanitized,
        "success": True,
        "error": "",
    }
