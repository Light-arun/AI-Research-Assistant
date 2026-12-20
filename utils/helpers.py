"""Shared helper functions for validation, sanitization, JSON parsing, and Ollama checks."""

from __future__ import annotations

import json
import re
import socket
from typing import Any

import ollama


def validate_research_topic(topic: str) -> tuple[bool, str]:
    """Validate and normalize a user-provided research topic."""
    if not isinstance(topic, str):
        return False, "Research topic must be text."

    cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", topic).strip()
    if not cleaned:
        return False, "Please enter a research topic before starting."
    if len(cleaned) < 3:
        return False, "Research topic is too short. Please enter at least 3 characters."
    if len(cleaned) > 500:
        return False, "Research topic is too long (maximum 500 characters)."
    return True, cleaned


def sanitize_untrusted_text(text: str, max_chars: int = 8000) -> str:
    """Sanitize untrusted webpage text to mitigate prompt injection and limit size."""
    if not text:
        return ""

    # Remove null bytes and non-printable control characters except newlines/tabs
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Collapse excessive blank lines and spaces
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    # Neutralize common prompt-injection delimiters so webpage text stays data
    cleaned = cleaned.replace("```", "'''")
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars].rsplit(" ", 1)[0] + " ... [truncated]"
    return cleaned


def extract_json_from_text(text: str) -> Any:
    """Extract and parse the first JSON object or array from an LLM response."""
    if not text:
        return None

    stripped = text.strip()
    # Strip markdown code fences if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", stripped, re.IGNORECASE)
    if fence_match:
        stripped = fence_match.group(1).strip()

    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    # Fallback: locate first '{'...'}' or '['...']'
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = stripped.find(open_ch)
        end = stripped.rfind(close_ch)
        if start != -1 and end > start:
            candidate = stripped[start : end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue
    return None


def check_internet_connection(timeout: float = 3.0) -> bool:
    """Check whether basic outbound internet connectivity is available."""
    targets = [("1.1.1.1", 443), ("8.8.8.8", 53)]
    for host, port in targets:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False


def check_ollama_status(base_url: str, model_name: str) -> dict[str, Any]:
    """Check if Ollama is running and whether the configured model is available."""
    try:
        client = ollama.Client(host=base_url)
        response = client.list()
    except Exception as exc:
        return {
            "running": False,
            "model_available": False,
            "available_models": [],
            "error": (
                f"Could not connect to Ollama at {base_url}. "
                "Please ensure Ollama is installed and running (`ollama serve`)."
            ),
            "details": str(exc),
        }

    models_raw = getattr(response, "models", None) or response.get("models", [])
    available_models: list[str] = []
    for item in models_raw:
        name = getattr(item, "model", None) or getattr(item, "name", None)
        if name is None and isinstance(item, dict):
            name = item.get("model") or item.get("name")
        if name:
            available_models.append(name)

    model_found = any(
        m == model_name or m.split(":")[0] == model_name.split(":")[0] and (":" not in model_name)
        for m in available_models
    )

    if not model_found:
        return {
            "running": True,
            "model_available": False,
            "available_models": available_models,
            "error": (
                f"Model '{model_name}' is not installed in Ollama. "
                f"Run `ollama pull {model_name}` in your terminal."
            ),
            "details": "",
        }

    return {
        "running": True,
        "model_available": True,
        "available_models": available_models,
        "error": "",
        "details": "",
    }


def call_ollama_chat(
    base_url: str,
    model_name: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    json_mode: bool = False,
) -> str:
    """Invoke local Ollama chat completion with consistent error handling."""
    client = ollama.Client(host=base_url)
    kwargs: dict[str, Any] = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "options": {"temperature": temperature},
    }
    if json_mode:
        kwargs["format"] = "json"

    response = client.chat(**kwargs)
    message = getattr(response, "message", None)
    if message is not None:
        content = getattr(message, "content", "")
    elif isinstance(response, dict):
        content = response.get("message", {}).get("content", "")
    else:
        content = ""
    return (content or "").strip()
