"""Streamlit UI for the Lightweight Local AI Research Assistant."""

from __future__ import annotations

from dataclasses import replace

import streamlit as st

from agents.research_agent import build_research_graph, create_initial_state
from database.db import delete_research, get_all_research, init_db, save_research
from utils.config import DEPTH_PRESETS, AppConfig, get_config
from utils.export_report import (
    generate_pdf_bytes,
    make_safe_filename,
    save_markdown_report,
    save_pdf_report,
)
from utils.helpers import (
    check_internet_connection,
    check_ollama_status,
    validate_research_topic,
)

st.set_page_config(
    page_title="AI Research Assistant",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle minimal styling: clean cards, light borders, blue accent, no clutter
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 1100px;
    }
    .minimal-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.75rem;
    }
    .badge {
        display: inline-block;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        background-color: #EFF6FF;
        color: #1D4ED8;
        border: 1px solid #BFDBFE;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_session_state(config: AppConfig) -> None:
    if "nav_page" not in st.session_state:
        st.session_state.nav_page = "New Research"
    if "ollama_base_url" not in st.session_state:
        st.session_state.ollama_base_url = config.ollama_base_url
    if "ollama_model" not in st.session_state:
        st.session_state.ollama_model = config.ollama_model
    if "max_sources" not in st.session_state:
        st.session_state.max_sources = config.max_sources
    if "current_result" not in st.session_state:
        st.session_state.current_result = None
    if "selected_history_id" not in st.session_state:
        st.session_state.selected_history_id = None
    if "topic_input" not in st.session_state:
        st.session_state.topic_input = ""


def _active_config(base_config: AppConfig) -> AppConfig:
    return replace(
        base_config,
        ollama_base_url=st.session_state.ollama_base_url,
        ollama_model=st.session_state.ollama_model,
        max_sources=min(int(st.session_state.max_sources), 5),
    )


def _render_sidebar(config: AppConfig) -> None:
    with st.sidebar:
        st.markdown("## 🔎 AI Research Assistant")
        st.caption("Local-first autonomous research using Ollama & DuckDuckGo")
        st.divider()

        if st.button("＋ New Research", use_container_width=True, type="primary"):
            st.session_state.nav_page = "New Research"
            st.session_state.current_result = None
            st.session_state.topic_input = ""
            st.rerun()

        nav_options = ["New Research", "Research History", "Settings", "About"]
        current_idx = nav_options.index(st.session_state.nav_page)
        selected = st.radio(
            "Navigation",
            nav_options,
            index=current_idx,
            label_visibility="collapsed",
        )
        if selected != st.session_state.nav_page:
            st.session_state.nav_page = selected
            st.rerun()

        st.divider()
        st.caption(f"Model: `{config.ollama_model}`")
        st.caption(f"Max sources: `{config.max_sources}`")


def _render_plan_section(plan: dict) -> None:
    if not plan:
        return
    st.subheader("Research Plan")
    st.markdown(
        f"""<div class="minimal-card">
        <strong>Main Objective:</strong><br>{plan.get("main_objective", "")}
        </div>""",
        unsafe_allow_html=True,
    )
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Important Subtopics**")
        for sub in plan.get("subtopics", []):
            st.markdown(f"- {sub}")
    with col2:
        st.markdown("**Research Questions**")
        for q in plan.get("research_questions", []):
            st.markdown(f"- {q}")

    queries = plan.get("search_queries", [])
    if queries:
        st.markdown("**Planned Search Queries**")
        st.markdown(" • ".join(f"`{q}`" for q in queries))


def _render_findings_section(evaluated_sources: list[dict], synthesis: dict) -> None:
    st.subheader("Research Findings & Source Analysis")

    if synthesis:
        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("**Agreements**")
            agreements = synthesis.get("agreements", [])
            if agreements:
                for item in agreements:
                    st.markdown(f"- {item}")
            else:
                st.caption("None identified.")
        with col2:
            st.markdown("**Contradictions**")
            contradictions = synthesis.get("contradictions", [])
            if contradictions:
                for item in contradictions:
                    st.markdown(f"- {item}")
            else:
                st.caption("No direct contradictions found.")
        with col3:
            st.markdown("**Information Gaps**")
            gaps = synthesis.get("information_gaps", [])
            if gaps:
                for item in gaps:
                    st.markdown(f"- {item}")
            else:
                st.caption("No major gaps noted.")

    if evaluated_sources:
        st.markdown("**Evaluated Sources**")
        for src in evaluated_sources:
            tier = src.get("quality_tier", "Medium")
            score = src.get("quality_score", 0.0)
            title = src.get("title") or src.get("url")
            url = src.get("url", "")
            with st.expander(f"{title} — Quality: {tier} ({score})"):
                st.markdown(f"**URL:** [{url}]({url})")
                st.caption(src.get("quality_notes", ""))
                if src.get("key_findings"):
                    st.markdown("**Key Findings:**")
                    for f in src["key_findings"]:
                        st.markdown(f"- {f}")
                if src.get("statistics"):
                    st.markdown("**Statistics:**")
                    for st_item in src["statistics"]:
                        st.markdown(f"- {st_item}")
                if src.get("limitations"):
                    st.caption(f"Source note: {src['limitations']}")


def _render_download_buttons(report_md: str, topic: str, config: AppConfig) -> None:
    col1, col2, _ = st.columns([1, 1, 2])
    md_filename = make_safe_filename(topic, "md")
    pdf_filename = make_safe_filename(topic, "pdf")

    with col1:
        st.download_button(
            label="Download Markdown (.md)",
            data=report_md.encode("utf-8"),
            file_name=md_filename,
            mime="text/markdown",
            use_container_width=True,
        )
    with col2:
        try:
            pdf_bytes = generate_pdf_bytes(report_md)
            st.download_button(
                label="Download PDF (.pdf)",
                data=pdf_bytes,
                file_name=pdf_filename,
                mime="application/pdf",
                use_container_width=True,
            )
        except Exception as exc:
            st.error(f"PDF export unavailable: {exc}")


def _run_research_workflow(topic: str, depth: str, config: AppConfig) -> None:
    # Pre-flight checks
    ollama_status = check_ollama_status(config.ollama_base_url, config.ollama_model)
    if not ollama_status["running"]:
        st.error(ollama_status["error"])
        return
    if not ollama_status["model_available"]:
        st.error(ollama_status["error"])
        if ollama_status["available_models"]:
            st.info(
                "Installed models: " + ", ".join(f"`{m}`" for m in ollama_status["available_models"])
            )
        return

    if not check_internet_connection():
        st.error(
            "Internet connection appears unavailable. Web search requires internet access, "
            "while local Ollama inference remains offline-ready."
        )
        return

    graph = build_research_graph()
    state = create_initial_state(topic=topic, depth=depth, config=config)

    node_labels = {
        "topic_analyzer": ("Analyzing research topic...", 0.12),
        "research_planner": ("Generating research plan...", 0.25),
        "web_search": ("Searching the web via DuckDuckGo...", 0.42),
        "content_extraction": ("Extracting readable webpage content...", 0.58),
        "information_analyzer": ("Analyzing sources individually with local LLM...", 0.75),
        "source_evaluator": ("Evaluating source quality & checking gaps...", 0.85),
        "report_generator": ("Writing structured research report...", 0.95),
        "final_report": ("Finalizing report...", 1.0),
    }

    progress_bar = st.progress(0.05, text="Starting research workflow...")
    status_box = st.status("Running autonomous research workflow...", expanded=True)
    merged_state = dict(state)

    try:
        for update in graph.stream(state, stream_mode="updates"):
            for node_name, node_output in update.items():
                if isinstance(node_output, dict):
                    merged_state.update(node_output)
                label, pct = node_labels.get(node_name, (f"Running {node_name}...", 0.5))
                progress_bar.progress(pct, text=label)
                status_box.write(f"✓ {label}")

        status_box.update(label="Research complete!", state="complete", expanded=False)
    except Exception as exc:
        status_box.update(label="Research failed", state="error", expanded=True)
        st.error(f"An error occurred during the research workflow: {exc}")
        return

    if merged_state.get("error"):
        st.error(merged_state["error"])
        return

    report_md = merged_state.get("report_markdown", "")
    summary = merged_state.get("summary", "")
    evaluated_sources = merged_state.get("evaluated_sources", [])
    plan = merged_state.get("plan", {})

    # Persist to SQLite and reports folder
    try:
        source_refs = [
            {"title": s.get("title", ""), "url": s.get("url", "")} for s in evaluated_sources
        ]
        save_research(
            db_path=config.database_path,
            topic=topic,
            depth=depth,
            summary=summary,
            report_markdown=report_md,
            source_urls=source_refs,
            plan=plan,
        )
        save_markdown_report(report_md, topic, config.reports_dir)
        save_pdf_report(report_md, topic, config.reports_dir)
    except Exception as exc:
        st.warning(f"Report generated, but saving to local history/disk failed: {exc}")

    st.session_state.current_result = merged_state


def _render_new_research_page(config: AppConfig) -> None:
    st.title("AI Research Assistant")
    st.markdown(
        "Plan, search, analyze, and generate cited research reports locally using **Ollama** "
        "and **DuckDuckGo** — with zero paid APIs."
    )

    with st.container(border=True):
        topic_input = st.text_input(
            "Research Topic",
            value=st.session_state.topic_input,
            placeholder="e.g., Impact of small language models on edge computing in 2025",
        )
        col1, col2 = st.columns([2, 1])
        with col1:
            depth = st.selectbox(
                "Research Depth",
                options=list(DEPTH_PRESETS.keys()),
                index=1,
                help="Controls source limit and follow-up search iterations.",
            )
            st.caption(DEPTH_PRESETS[depth].description)
        with col2:
            st.write("")
            st.write("")
            start_clicked = st.button("Start Research", type="primary", use_container_width=True)

    if start_clicked:
        is_valid, cleaned_or_err = validate_research_topic(topic_input)
        if not is_valid:
            st.warning(cleaned_or_err)
        else:
            st.session_state.topic_input = cleaned_or_err
            _run_research_workflow(cleaned_or_err, depth, config)

    result = st.session_state.current_result
    if result:
        if result.get("warnings"):
            with st.expander(f"Notices ({len(result['warnings'])})", expanded=False):
                for w in result["warnings"]:
                    st.caption(f"• {w}")

        _render_plan_section(result.get("plan", {}))
        _render_findings_section(
            result.get("evaluated_sources", []),
            result.get("synthesis", {}),
        )
        st.divider()
        st.subheader("Final Research Report")
        _render_download_buttons(
            result.get("report_markdown", ""),
            result.get("topic", "research"),
            config,
        )
        st.markdown(result.get("report_markdown", ""))

    # Compact recent history preview on dashboard
    try:
        recent = get_all_research(config.database_path)[:3]
    except Exception:
        recent = []

    if recent and not result:
        st.divider()
        st.subheader("Recent Research History")
        for item in recent:
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.markdown(f"**{item['topic']}**")
                    st.caption(f"{item['created_at']} • {item['depth']}")
                with c2:
                    if st.button("View", key=f"dash_view_{item['id']}", use_container_width=True):
                        st.session_state.selected_history_id = item["id"]
                        st.session_state.nav_page = "Research History"
                        st.rerun()


def _render_history_page(config: AppConfig) -> None:
    st.title("Research History")
    try:
        records = get_all_research(config.database_path)
    except Exception as exc:
        st.error(f"Could not load research history from SQLite: {exc}")
        return

    if not records:
        st.info("No saved research sessions yet. Start a new research task to see it here.")
        return

    for record in records:
        expanded = st.session_state.selected_history_id == record["id"]
        with st.expander(
            f"{record['topic']} — {record['created_at']} ({record['depth']})",
            expanded=expanded,
        ):
            st.markdown(f"**Summary:** {record['summary']}")
            if record["source_urls"]:
                st.markdown("**Sources:**")
                for src in record["source_urls"]:
                    if isinstance(src, dict):
                        st.markdown(f"- [{src.get('title') or src.get('url')}]({src.get('url')})")
                    else:
                        st.markdown(f"- {src}")

            _render_download_buttons(record["report_markdown"], record["topic"], config)
            st.divider()
            st.markdown(record["report_markdown"])

            if st.button(
                "Delete Session",
                key=f"del_{record['id']}",
                type="secondary",
            ):
                if delete_research(config.database_path, record["id"]):
                    if st.session_state.selected_history_id == record["id"]:
                        st.session_state.selected_history_id = None
                    st.rerun()


def _render_settings_page(config: AppConfig) -> None:
    st.title("Settings")
    st.caption("All inference runs locally via Ollama. No external API keys are used.")

    status = check_ollama_status(config.ollama_base_url, config.ollama_model)
    if status["running"] and status["model_available"]:
        st.success(f"Ollama is running. Active model `{config.ollama_model}` is ready.")
    elif status["running"]:
        st.warning(status["error"])
    else:
        st.error(status["error"])

    with st.form("settings_form"):
        base_url = st.text_input("Ollama Base URL", value=config.ollama_base_url)
        available = status.get("available_models", [])
        if available:
            default_idx = (
                available.index(config.ollama_model) if config.ollama_model in available else 0
            )
            model_name = st.selectbox("Local Ollama Model", options=available, index=default_idx)
        else:
            model_name = st.text_input("Local Ollama Model", value=config.ollama_model)

        max_sources = st.slider(
            "Default Maximum Sources",
            min_value=1,
            max_value=5,
            value=config.max_sources,
        )
        saved = st.form_submit_button("Save Settings", type="primary")
        if saved:
            st.session_state.ollama_base_url = base_url.strip() or "http://localhost:11434"
            st.session_state.ollama_model = model_name.strip() or "llama3.2:3b"
            st.session_state.max_sources = max_sources
            st.success("Settings updated for this session.")


def _render_about_page() -> None:
    st.title("About AI Research Assistant")
    st.markdown(
        """
**AI Research Assistant** is a lightweight, privacy-focused autonomous research tool built with:
- **Local LLM Runtime:** Ollama (`llama3.2:3b` by default)
- **Agent Orchestration:** LangGraph (`Topic Analyzer → Planner → Web Search → Content Extraction → Information Analyzer → Source Quality Evaluator → Report Generator → Final Report`)
- **Web Search & Extraction:** DuckDuckGo + BeautifulSoup
- **Storage:** Local SQLite (`database/research_history.db`)
- **Exports:** Markdown (`.md`) and PDF (`.pdf`)

### Privacy & Reliability
- No paid APIs, cloud LLMs, or API keys are required.
- Retrieved webpage content is sanitized and treated as untrusted data.
- Webpages are processed individually to keep RAM consumption low.
- Research iterations are capped at 2 additional searches to prevent runaway loops.
"""
    )


def main() -> None:
    base_config = get_config()
    init_db(base_config.database_path)
    _init_session_state(base_config)
    config = _active_config(base_config)

    _render_sidebar(config)

    page = st.session_state.nav_page
    if page == "New Research":
        _render_new_research_page(config)
    elif page == "Research History":
        _render_history_page(config)
    elif page == "Settings":
        _render_settings_page(config)
    elif page == "About":
        _render_about_page()


if __name__ == "__main__":
    main()
