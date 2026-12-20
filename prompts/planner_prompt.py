"""Prompts for analyzing the research topic and generating a structured research plan."""

TOPIC_ANALYZER_SYSTEM_PROMPT = (
    "You are a senior research analyst. Analyze the user's research topic and "
    "identify its core intent, scope, and key dimensions. "
    "Respond ONLY with valid JSON."
)


def build_topic_analyzer_prompt(topic: str) -> str:
    return f"""Analyze the following research topic and return a JSON object with:
- "core_subject": concise phrase describing the main subject
- "intent": what the user wants to learn or evaluate
- "key_areas": list of 3 to 5 key areas that must be investigated
- "scope_notes": brief note on any ambiguity or time sensitivity

Research Topic: {topic}

Return valid JSON only."""


PLANNER_SYSTEM_PROMPT = (
    "You are a research planning specialist. Create a focused, actionable research plan "
    "with concise web search queries suitable for DuckDuckGo. "
    "Respond ONLY with valid JSON."
)


def build_planner_prompt(topic: str, topic_analysis: dict, num_queries: int) -> str:
    key_areas = ", ".join(topic_analysis.get("key_areas", []))
    core_subject = topic_analysis.get("core_subject", topic)
    return f"""Create a structured research plan for the topic below.

Topic: {topic}
Core Subject: {core_subject}
Key Areas: {key_areas}

Return a JSON object with these exact keys:
- "main_objective": clear 1-2 sentence research objective
- "subtopics": list of 3 to 5 important subtopics to cover
- "research_questions": list of 3 to 5 specific questions to answer
- "search_queries": list of exactly {num_queries} concise, distinct DuckDuckGo search queries

Return valid JSON only."""
