"""Application configuration loaded from environment variables with safe defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class DepthSettings:
    """Configuration parameters for a research depth preset."""

    name: str
    max_sources: int
    max_additional_iterations: int
    num_queries: int
    max_webpage_chars: int
    description: str


DEPTH_PRESETS: dict[str, DepthSettings] = {
    "Quick Research": DepthSettings(
        name="Quick Research",
        max_sources=3,
        max_additional_iterations=0,
        num_queries=2,
        max_webpage_chars=5000,
        description="Fast overview using up to 3 sources with no follow-up search.",
    ),
    "Standard Research": DepthSettings(
        name="Standard Research",
        max_sources=5,
        max_additional_iterations=1,
        num_queries=3,
        max_webpage_chars=8000,
        description="Balanced research using up to 5 sources and up to 1 follow-up search.",
    ),
    "Detailed Research": DepthSettings(
        name="Detailed Research",
        max_sources=5,
        max_additional_iterations=2,
        num_queries=4,
        max_webpage_chars=10000,
        description="Thorough analysis using up to 5 sources and up to 2 follow-up searches.",
    ),
}


@dataclass(frozen=True)
class AppConfig:
    """Runtime configuration for the Local AI Research Assistant."""

    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    max_sources: int = min(int(os.getenv("MAX_SOURCES", "5")), 5)
    max_iterations: int = min(int(os.getenv("MAX_ITERATIONS", "2")), 2)
    max_webpage_chars: int = int(os.getenv("MAX_WEBPAGE_CHARS", "8000"))
    request_timeout: int = int(os.getenv("REQUEST_TIMEOUT", "12"))
    database_path: Path = BASE_DIR / os.getenv("DATABASE_PATH", "database/research_history.db")
    reports_dir: Path = BASE_DIR / os.getenv("REPORTS_DIR", "reports")


def get_config() -> AppConfig:
    """Return the application configuration instance."""
    return AppConfig()
