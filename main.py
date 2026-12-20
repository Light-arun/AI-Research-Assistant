"""Application entry point for launching the Streamlit UI or running CLI research."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from agents.research_agent import build_research_graph, create_initial_state
from database.db import init_db, save_research
from utils.config import DEPTH_PRESETS, get_config
from utils.export_report import save_markdown_report, save_pdf_report
from utils.helpers import check_ollama_status, validate_research_topic


def run_cli_research(topic: str, depth: str) -> int:
    """Execute a research workflow from the command line and export Markdown + PDF."""
    is_valid, cleaned_or_err = validate_research_topic(topic)
    if not is_valid:
        print(f"Error: {cleaned_or_err}")
        return 1

    config = get_config()
    init_db(config.database_path)

    status = check_ollama_status(config.ollama_base_url, config.ollama_model)
    if not status["running"] or not status["model_available"]:
        print(f"Ollama check failed: {status['error']}")
        return 1

    graph = build_research_graph()
    state = create_initial_state(topic=cleaned_or_err, depth=depth, config=config)

    print(f"Starting {depth} on: {cleaned_or_err}")
    final_state = dict(state)
    for update in graph.stream(state, stream_mode="updates"):
        for node_name, output in update.items():
            if isinstance(output, dict):
                final_state.update(output)
            print(f"  [done] {node_name}")

    if final_state.get("error"):
        print(f"Workflow error: {final_state['error']}")
        return 1

    report_md = final_state.get("report_markdown", "")
    summary = final_state.get("summary", "")
    evaluated_sources = final_state.get("evaluated_sources", [])
    source_refs = [
        {"title": s.get("title", ""), "url": s.get("url", "")} for s in evaluated_sources
    ]

    record_id = save_research(
        db_path=config.database_path,
        topic=cleaned_or_err,
        depth=depth,
        summary=summary,
        report_markdown=report_md,
        source_urls=source_refs,
        plan=final_state.get("plan", {}),
    )
    md_path = save_markdown_report(report_md, cleaned_or_err, config.reports_dir)
    pdf_path = save_pdf_report(report_md, cleaned_or_err, config.reports_dir)

    print(f"\nSaved to SQLite (ID: {record_id})")
    print(f"Markdown report: {md_path}")
    print(f"PDF report:      {pdf_path}")
    return 0


def launch_ui() -> int:
    """Launch the Streamlit web interface."""
    app_path = Path(__file__).resolve().parent / "app.py"
    cmd = [sys.executable, "-m", "streamlit", "run", str(app_path)]
    return subprocess.call(cmd)


def main() -> int:
    parser = argparse.ArgumentParser(description="Lightweight Local AI Research Assistant")
    parser.add_argument("--topic", type=str, help="Run a headless CLI research task on this topic")
    parser.add_argument(
        "--depth",
        type=str,
        default="Standard Research",
        choices=list(DEPTH_PRESETS.keys()),
        help="Research depth preset for CLI mode",
    )
    args = parser.parse_args()

    if args.topic:
        return run_cli_research(args.topic, args.depth)
    return launch_ui()


if __name__ == "__main__":
    raise SystemExit(main())
