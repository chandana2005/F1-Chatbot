
"""
Tavily Web Search Service for F1 Chatbot.
Prioritizes Formula 1 sources and filters irrelevant results.
"""

import logging
import re
import time
from typing import Any, Dict

from tavily import TavilyClient

from backend.app.config import settings

logger = logging.getLogger(__name__)

MAX_RESULTS = 5
CACHE_TTL_SECONDS = 600

F1_DOMAINS = [
    "formula1.com",
    "fia.com",
    "autosport.com",
    "motorsport.com",
    "the-race.com",
    "racefans.net",
    "planetf1.com",
    "crash.net",
]

_search_cache: Dict[str, Dict[str, Any]] = {}
_tavily_client = None


def _get_client():
    global _tavily_client

    if _tavily_client is not None:
        return _tavily_client

    if not settings.is_tavily_configured:
        raise ValueError("Tavily API key is not configured.")

    _tavily_client = TavilyClient(
        api_key=settings.tavily_api_key
    )

    return _tavily_client


def _is_f1_related(item: Dict[str, Any]) -> bool:
    """Reject search results that do not appear to concern Formula 1."""

    title = item.get("title", "") or ""
    content = item.get("content", "") or ""
    url = item.get("url", "") or ""

    text = f"{title} {content} {url}".lower()

    patterns = [
        r"\bformula\s*1\b",
        r"\bformula\s*one\b",
        r"\bf1\b",
        r"\bgrand prix\b",
        r"\bfia formula one\b",
    ]

    return any(re.search(pattern, text) for pattern in patterns)


def _is_recent_news_query(query: str) -> bool:
    """Identify questions asking for current or recent F1 news."""

    pattern = (
        r"\blatest\b|\btoday\b|\bcurrent\b|\bcurrently\b|"
        r"\brecent\b|\bnews\b|\bupdates?\b|\byesterday\b|"
        r"\bthis week\b|\bannounced\b|\bbreaking\b"
    )

    return bool(re.search(pattern, query.lower()))


def search_f1_web(query: str) -> Dict[str, Any]:
    """
    Search for Formula 1 information using Tavily.
    Recent-news questions use the news topic and a recent time range.
    """

    cleaned_query = " ".join(query.strip().split())

    if not cleaned_query:
        return {
            "status": "error",
            "message": "Search query cannot be empty."
        }

    recent_news = _is_recent_news_query(cleaned_query)

    search_query = f"{cleaned_query} Formula 1 F1 motorsport"

    cache_key = (
        f"f1_news:{search_query.lower()}"
        if recent_news
        else f"f1_general:{search_query.lower()}"
    )

    current_time = time.time()

    cached = _search_cache.get(cache_key)

    if cached and current_time - cached["timestamp"] < CACHE_TTL_SECONDS:
        logger.info("Using cached Tavily search results.")
        return cached["data"]

    try:
        client = _get_client()

        logger.info(
            "Performing Tavily %s search for Formula 1.",
            "news" if recent_news else "general"
        )

        search_options = {
            "query": search_query,
            "search_depth": "basic",
            "max_results": MAX_RESULTS,
            "include_answer": False,
            "include_domains": F1_DOMAINS,
        }

        if recent_news:
            search_options["topic"] = "news"
            search_options["time_range"] = "week"
        else:
            search_options["topic"] = "general"

        response = client.search(**search_options)

        results = []

        for item in response.get("results", []):
            if not _is_f1_related(item):
                logger.info(
                    "Discarding unrelated search result: %s",
                    item.get("title", "Untitled")
                )
                continue

            results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
            })

        if not results:
            logger.warning(
                "Tavily returned no relevant Formula 1 results."
            )

            return {
                "status": "error",
                "message": (
                    "No relevant Formula 1 search results were found. "
                    "Try a more specific question."
                )
            }

        data = {
            "status": "success",
            "query": cleaned_query,
            "results": results,
        }

        _search_cache[cache_key] = {
            "timestamp": current_time,
            "data": data,
        }

        return data

    except Exception as exc:
        logger.exception("Tavily search failed.")

        return {
            "status": "error",
            "message": "Web search is temporarily unavailable."
        }
