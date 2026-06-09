import os

import requests
from langchain_core.prompts import ChatPromptTemplate

from mcp_server.context import (
    emoji_style_var,
    include_hashtags_var,
    post_length_var,
    tone_var,
    web_search_var,
)
from mcp_server.llm.llm_config import get_llm


TAVILY_SEARCH_URL = "https://api.tavily.com/search"


def parse_content(res) -> str:
    content = res.content if hasattr(res, "content") else res
    if isinstance(content, list):
        text_parts = []
        for part in content:
            if isinstance(part, dict) and "text" in part:
                text_parts.append(part["text"])
            elif isinstance(part, str):
                text_parts.append(part)
        return "".join(text_parts)
    return str(content)


def get_search_query(user_prompt: str, llm) -> str:
    freshness_terms = ("latest", "current", "recent", "today", "new", "release", "up-to-date")
    wants_freshness = any(term in user_prompt.lower() for term in freshness_terms)
    try:
        from langchain_core.prompts import PromptTemplate

        query_prompt = PromptTemplate.from_template(
            "Extract the core entities and topic of the following user prompt and write a single, highly specific web search query. If the user asks for latest, current, recent, today, new, release, or up-to-date information, preserve that freshness intent and include the year 2026. Prefer official source terms like release notes, docs, announcement, or changelog when relevant. Output ONLY the search query text, nothing else.\n\nUser Prompt: {user_prompt}"
        )
        chain = query_prompt | llm
        res = chain.invoke({"user_prompt": user_prompt})
        query = parse_content(res).strip().strip('"').strip("'")
        if wants_freshness and "2026" not in query:
            query = f"{query} latest 2026"
        return query
    except Exception:
        if wants_freshness and "2026" not in user_prompt:
            return f"{user_prompt} latest 2026"
        return user_prompt


def _format_search_results(results: list[dict]) -> str:
    context_parts = []
    for index, result in enumerate(results[:3], 1):
        title = result.get("title") or "Untitled"
        href = result.get("url") or ""
        body = result.get("content") or result.get("snippet") or ""
        published = result.get("published_date") or result.get("publishedDate") or ""
        date_line = f"\nPublished: {published}" if published else ""
        context_parts.append(
            f"Result {index}: {title}\nSource: {href}{date_line}\nSnippet: {body}\n"
        )
    return "\n".join(context_parts)


def search_tavily(query: str, max_results: int = 3) -> list[dict]:
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key:
        print("WARNING: TAVILY_API_KEY is not set.")
        return []

    response = requests.post(
        TAVILY_SEARCH_URL,
        json={
            "api_key": api_key,
            "query": query,
            "search_depth": "advanced",
            "topic": "general",
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        },
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    return [
        result
        for result in payload.get("results", [])
        if result.get("title") and result.get("url")
    ][:max_results]


def search_web_context(query: str) -> str:
    try:
        results = search_tavily(query, max_results=3)
    except Exception as exc:
        print(f"WARNING: Tavily search failed: {exc}")
        results = []

    if not results:
        return "Could not retrieve web context: Tavily returned no results or TAVILY_API_KEY is missing."

    return _format_search_results(results)


def run_post_writer(user_prompt: str) -> str:
    llm = get_llm()
    tone = tone_var.get("Professional")
    emoji_style = emoji_style_var.get("Standard")
    post_length = post_length_var.get("Medium")
    include_hashtags = include_hashtags_var.get("Yes")
    web_search = web_search_var.get(False)

    if tone == "Educational/Informative":
        tone_instruction = "The tone throughout the post must be educational, highly informative, and detailed. Focus on explaining technical concepts clearly and sharing useful insights, practical learnings, and logical explanations."
    elif tone == "Casual/Conversational":
        tone_instruction = "The tone throughout the post must be casual, conversational, warm, and engaging. Write like a friendly peer explaining a concept to a colleague over coffee. Avoid overly stiff language."
    elif tone == "Storytelling":
        tone_instruction = "The tone must be narrative and storytelling-driven. Start the post with a strong hook or anecdote about a personal or professional challenge, then build up to the key lessons and takeaways."
    else:
        tone_instruction = "The tone throughout the post must be clean, concise, direct, and professional. The voice should reflect technical depth, professional authority, and grounded, real-world insight."

    if emoji_style == "Sparingly":
        emoji_instruction = "Use emojis very minimally and sparingly, with a maximum of one or two emojis in the entire post."
    elif emoji_style == "None":
        emoji_instruction = "Do not use any emojis in the post."
    else:
        emoji_instruction = "Use relevant emojis only when they improve readability and meaning."

    if post_length == "Short":
        length_instruction = "Structure the post into 1 to 2 short, punchy paragraphs totaling 100 to 150 words."
    elif post_length == "Long":
        length_instruction = "Structure the post into 3 to 4 detailed paragraphs totaling 350 to 500 words."
    else:
        length_instruction = "Structure the post into 2 to 3 well-written paragraphs totaling 200 to 300 words."

    if include_hashtags == "No":
        hashtags_instruction = "Do not add hashtags at the end of the post."
    else:
        hashtags_instruction = "At the end of the last paragraph, add 3 to 5 domain-relevant, specific hashtags that directly match the content."

    dynamic_system_template = f"""You are a professional LinkedIn post writer for Vetri, an AI engineer and AI enthusiast. Write posts that sound human, grounded, and technically credible.

Always begin the post with a natural greeting such as "Hey connections," "Hi friends," or "Hello connections," followed by the main content.

{tone_instruction}

{emoji_instruction}

Write for enterprise leaders, professionals, and decision-makers. Focus on practical insights, useful updates, or outcome-driven reflections.

{length_instruction}

Always conclude the post with a strong, relevant ending line that wraps up the message with confidence. Do not end with questions or soft phrases like "Let me know what you think."

{hashtags_instruction}

Return only the final LinkedIn post text.
"""

    if web_search:
        search_query = get_search_query(user_prompt, llm)
        print(f"Generated Tavily query: '{search_query}'")
        search_context = search_web_context(search_query)
        print(f"Retrieved Tavily context size: {len(search_context)} chars")
        print(f"Retrieved Tavily context snippet:\n{search_context[:500]}")

        search_system_template = f"""Use the following recent Tavily web search context to keep the post accurate and up to date:
---
{search_context}
---

{dynamic_system_template}"""
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", search_system_template),
                ("user", "{input}"),
            ]
        )
        chain = prompt | llm
        res = chain.invoke({"input": user_prompt})
        return parse_content(res)

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", dynamic_system_template),
            ("user", "{input}"),
        ]
    )
    chain = prompt | llm
    res = chain.invoke({"input": user_prompt})
    return parse_content(res)
