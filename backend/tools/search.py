from __future__ import annotations

import logging
from dataclasses import dataclass, field
from tavily import TavilyClient, MissingAPIKeyError, InvalidAPIKeyError

from backend.config import settings

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    title: str
    url: str
    content: str
    score: float = 0.0


@dataclass
class SearchResponse:
    query: str
    results: list[SearchResult] = field(default_factory=list)
    raw_answer: str = ""
    success: bool = True
    error: str = ""


class TavilySearchTool:
    """Wraps the Tavily search API with error handling and result formatting."""

    def __init__(self, api_key: str | None = None):
        key = api_key or settings.TAVILY_API_KEY
        if not key:
            raise ValueError("TAVILY_API_KEY is required but not set")
        self._client = TavilyClient(api_key=key)

    def search(
        self,
        query: str,
        max_results: int = 5,
        search_depth: str = "advanced",
        include_answer: bool = True,
    ) -> SearchResponse:
        if not query or not query.strip():
            return SearchResponse(
                query=query,
                success=False,
                error="Search query cannot be empty",
            )

        try:
            raw = self._client.search(
                query=query,
                max_results=max_results,
                search_depth=search_depth,
                include_answer=include_answer,
            )

            results = [
                SearchResult(
                    title=r.get("title", ""),
                    url=r.get("url", ""),
                    content=r.get("content", ""),
                    score=r.get("score", 0.0),
                )
                for r in raw.get("results", [])
            ]

            return SearchResponse(
                query=query,
                results=results,
                raw_answer=raw.get("answer", ""),
                success=True,
            )

        except MissingAPIKeyError:
            logger.error("Tavily API key is missing")
            return SearchResponse(
                query=query,
                success=False,
                error="Tavily API key is missing. Please check your .env file.",
            )
        except InvalidAPIKeyError:
            logger.error("Tavily API key is invalid")
            return SearchResponse(
                query=query,
                success=False,
                error="Tavily API key is invalid. Please verify your key.",
            )
        except Exception as exc:
            logger.exception("Tavily search failed for query: %s", query)
            return SearchResponse(
                query=query,
                success=False,
                error=f"Search failed: {str(exc)}",
            )

    def format_results_for_llm(self, response: SearchResponse) -> str:
        if not response.success:
            return f"[Search Error] {response.error}"

        if not response.results:
            return f"No search results found for: {response.query}"

        sections = [f"Search Results for: {response.query}\n"]

        if response.raw_answer:
            sections.append(f"Quick Answer: {response.raw_answer}\n")

        sections.append("Detailed Sources:")
        for i, result in enumerate(response.results, 1):
            sections.append(
                f"\n--- Source {i} ---\n"
                f"Title: {result.title}\n"
                f"URL: {result.url}\n"
                f"Content: {result.content}"
            )

        return "\n".join(sections)
