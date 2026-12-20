"""LangGraph agentic workflow for the Local AI Research Assistant."""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agents.information_analyzer import analyze_single_source, synthesize_findings
from agents.report_generator import generate_research_report
from agents.research_planner import analyze_research_topic, create_research_plan
from tools.source_evaluator import evaluate_sources
from tools.web_search import normalize_url, search_web
from tools.webpage_reader import read_webpage
from utils.config import AppConfig, DEPTH_PRESETS


class ResearchState(TypedDict, total=False):
    """State passed through the LangGraph research workflow."""

    topic: str
    depth: str
    ollama_base_url: str
    ollama_model: str
    max_sources: int
    max_additional_iterations: int
    num_queries: int
    max_webpage_chars: int
    request_timeout: int

    iteration: int
    topic_analysis: dict[str, Any]
    plan: dict[str, Any]
    pending_queries: list[str]
    seen_urls: list[str]
    search_results: list[dict[str, str]]
    extracted_pages: list[dict[str, Any]]
    source_analyses: list[dict[str, Any]]
    evaluated_sources: list[dict[str, Any]]
    synthesis: dict[str, Any]
    report_markdown: str
    summary: str
    warnings: list[str]
    error: str


def build_research_graph():
    """Construct and compile the LangGraph StateGraph for research."""
    graph = StateGraph(ResearchState)

    graph.add_node("topic_analyzer", _node_topic_analyzer)
    graph.add_node("research_planner", _node_research_planner)
    graph.add_node("web_search", _node_web_search)
    graph.add_node("content_extraction", _node_content_extraction)
    graph.add_node("information_analyzer", _node_information_analyzer)
    graph.add_node("source_evaluator", _node_source_evaluator)
    graph.add_node("report_generator", _node_report_generator)
    graph.add_node("final_report", _node_final_report)

    graph.add_edge(START, "topic_analyzer")
    graph.add_edge("topic_analyzer", "research_planner")
    graph.add_edge("research_planner", "web_search")
    graph.add_edge("web_search", "content_extraction")
    graph.add_edge("content_extraction", "information_analyzer")
    graph.add_edge("information_analyzer", "source_evaluator")

    graph.add_conditional_edges(
        "source_evaluator",
        _should_iterate_or_report,
        {
            "iterate": "web_search",
            "report": "report_generator",
        },
    )

    graph.add_edge("report_generator", "final_report")
    graph.add_edge("final_report", END)

    return graph.compile()


def create_initial_state(
    topic: str,
    depth: str,
    config: AppConfig,
) -> ResearchState:
    """Build the initial workflow state from user inputs and configuration."""
    preset = DEPTH_PRESETS.get(depth, DEPTH_PRESETS["Standard Research"])
    return {
        "topic": topic,
        "depth": preset.name,
        "ollama_base_url": config.ollama_base_url,
        "ollama_model": config.ollama_model,
        "max_sources": min(preset.max_sources, config.max_sources, 5),
        "max_additional_iterations": min(
            preset.max_additional_iterations, config.max_iterations, 2
        ),
        "num_queries": preset.num_queries,
        "max_webpage_chars": min(preset.max_webpage_chars, config.max_webpage_chars),
        "request_timeout": config.request_timeout,
        "iteration": 0,
        "seen_urls": [],
        "search_results": [],
        "extracted_pages": [],
        "source_analyses": [],
        "evaluated_sources": [],
        "synthesis": {},
        "warnings": [],
        "error": "",
    }


def _node_topic_analyzer(state: ResearchState) -> dict[str, Any]:
    try:
        analysis = analyze_research_topic(
            topic=state["topic"],
            base_url=state["ollama_base_url"],
            model_name=state["ollama_model"],
        )
        return {"topic_analysis": analysis}
    except Exception as exc:
        return {
            "topic_analysis": {"core_subject": state["topic"], "key_areas": [state["topic"]]},
            "warnings": state.get("warnings", []) + [f"Topic analysis fallback: {exc}"],
        }


def _node_research_planner(state: ResearchState) -> dict[str, Any]:
    try:
        plan = create_research_plan(
            topic=state["topic"],
            topic_analysis=state.get("topic_analysis", {}),
            num_queries=state.get("num_queries", 3),
            base_url=state["ollama_base_url"],
            model_name=state["ollama_model"],
        )
        return {
            "plan": plan,
            "pending_queries": list(plan.get("search_queries", [state["topic"]])),
        }
    except Exception as exc:
        fallback_queries = [state["topic"]]
        return {
            "plan": {
                "main_objective": f"Research {state['topic']}",
                "subtopics": [state["topic"]],
                "research_questions": [f"What are the key facts about {state['topic']}?"],
                "search_queries": fallback_queries,
            },
            "pending_queries": fallback_queries,
            "warnings": state.get("warnings", []) + [f"Planner fallback: {exc}"],
        }


def _node_web_search(state: ResearchState) -> dict[str, Any]:
    queries = state.get("pending_queries") or [state["topic"]]
    existing_sources = len(state.get("source_analyses", []))
    remaining_budget = max(1, state.get("max_sources", 5) - existing_sources)
    seen = set(state.get("seen_urls", []))

    result = search_web(queries=queries, max_sources=remaining_budget, existing_urls=seen)
    new_results = result.get("results", [])
    warnings = list(state.get("warnings", []))
    if result.get("error"):
        warnings.append(result["error"])

    updated_seen = list(seen | {normalize_url(item["url"]) for item in new_results})
    return {
        "search_results": new_results,
        "seen_urls": updated_seen,
        "pending_queries": [],
        "warnings": warnings,
    }


def _node_content_extraction(state: ResearchState) -> dict[str, Any]:
    search_results = state.get("search_results", [])
    timeout = state.get("request_timeout", 12)
    max_chars = state.get("max_webpage_chars", 8000)

    extracted: list[dict[str, Any]] = []
    warnings = list(state.get("warnings", []))

    # Extract webpages one by one
    for item in search_results:
        url = item["url"]
        page = read_webpage(url=url, timeout=timeout, max_chars=max_chars)
        if page.get("success"):
            extracted.append(
                {
                    "url": url,
                    "title": page.get("title") or item.get("title") or url,
                    "snippet": item.get("snippet", ""),
                    "content": page.get("content", ""),
                }
            )
        else:
            warnings.append(f"Skipped {url}: {page.get('error', 'inaccessible')}")

    return {
        "extracted_pages": extracted,
        "warnings": warnings,
    }


def _node_information_analyzer(state: ResearchState) -> dict[str, Any]:
    pages = state.get("extracted_pages", [])
    plan = state.get("plan", {})
    objective = plan.get("main_objective", state["topic"])
    analyses = list(state.get("source_analyses", []))
    warnings = list(state.get("warnings", []))

    # Process each webpage individually to minimize memory and context size
    for page in pages:
        try:
            analysis = analyze_single_source(
                topic=state["topic"],
                objective=objective,
                source=page,
                base_url=state["ollama_base_url"],
                model_name=state["ollama_model"],
            )
            analyses.append(analysis)
        except Exception as exc:
            warnings.append(f"Analysis failed for {page.get('url')}: {exc}")

    # Clear raw extracted page text from state immediately after analysis
    return {
        "source_analyses": analyses,
        "extracted_pages": [],
        "warnings": warnings,
    }


def _node_source_evaluator(state: ResearchState) -> dict[str, Any]:
    analyses = state.get("source_analyses", [])
    evaluated = evaluate_sources(analyses)

    iteration = state.get("iteration", 0)
    max_additional = state.get("max_additional_iterations", 2)
    under_source_limit = len(evaluated) < state.get("max_sources", 5)
    can_iterate = iteration < max_additional and under_source_limit

    plan = state.get("plan", {})
    try:
        synthesis = synthesize_findings(
            topic=state["topic"],
            objective=plan.get("main_objective", state["topic"]),
            research_questions=plan.get("research_questions", []),
            source_analyses=evaluated,
            can_iterate=can_iterate,
            base_url=state["ollama_base_url"],
            model_name=state["ollama_model"],
        )
    except Exception as exc:
        synthesis = {
            "agreements": [],
            "contradictions": [],
            "information_gaps": [f"Synthesis error: {exc}"],
            "needs_more_info": False,
            "refined_query": "",
        }

    next_queries: list[str] = []
    next_iteration = iteration
    if synthesis.get("needs_more_info") and synthesis.get("refined_query"):
        next_queries = [synthesis["refined_query"]]
        next_iteration = iteration + 1

    return {
        "evaluated_sources": evaluated,
        "synthesis": synthesis,
        "pending_queries": next_queries,
        "iteration": next_iteration,
    }


def _should_iterate_or_report(state: ResearchState) -> str:
    if state.get("pending_queries"):
        return "iterate"
    return "report"


def _node_report_generator(state: ResearchState) -> dict[str, Any]:
    try:
        report_md, summary = generate_research_report(
            topic=state["topic"],
            depth=state.get("depth", "Standard Research"),
            plan=state.get("plan", {}),
            synthesis=state.get("synthesis", {}),
            evaluated_sources=state.get("evaluated_sources", []),
            base_url=state["ollama_base_url"],
            model_name=state["ollama_model"],
        )
        return {
            "report_markdown": report_md,
            "summary": summary,
        }
    except Exception as exc:
        return {
            "report_markdown": "",
            "summary": "",
            "error": f"Report generation failed: {exc}",
        }


def _node_final_report(state: ResearchState) -> dict[str, Any]:
    # Final validation/cleanup step before returning END
    report = state.get("report_markdown", "").strip()
    if not report and not state.get("error"):
        return {"error": "Final report was empty."}
    return {}
