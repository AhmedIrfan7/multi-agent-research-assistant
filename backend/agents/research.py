from __future__ import annotations

import json
import logging
from anthropic import Anthropic

from backend.config import settings
from backend.tools.search import TavilySearchTool

logger = logging.getLogger(__name__)

RESEARCH_SYSTEM_PROMPT = """You are the Research Agent in a multi-agent business research system.
Your job is to analyze search results about companies and produce structured research findings.

You will receive:
1. The user's query (already validated for clarity)
2. Raw search results from the Tavily search API
3. Any previous conversation history for context

Your tasks:
- Extract and organize the most relevant information from the search results.
- Focus on answering the user's specific question.
- Identify key facts: financials, news, leadership, products, competitors, or
  whatever the query asks about.
- Assess your confidence in the research quality on a scale of 0 to 10.

Confidence scoring guidelines:
- 8 to 10: Multiple high-quality sources directly addressing the query.
- 6 to 7: Decent coverage with some relevant information found.
- 4 to 5: Partial information; key aspects of the query are unanswered.
- 0 to 3: Very little relevant information; mostly tangential results.

You MUST respond with valid JSON only, no other text. Use this exact schema:
{
  "research_findings": "detailed, well-organized findings as a string",
  "confidence_score": <number from 0 to 10>,
  "key_facts": ["list", "of", "key", "facts", "found"],
  "sources_used": <number of sources that were relevant>,
  "gaps": "description of what information is missing or incomplete"
}
"""


class ResearchAgent:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        tavily_key: str | None = None,
    ):
        self._client = Anthropic(api_key=api_key or settings.ANTHROPIC_API_KEY)
        self._model = model or settings.MODEL_NAME
        self._search = TavilySearchTool(api_key=tavily_key)

    def research(
        self,
        query: str,
        conversation_history: list[dict] | None = None,
        previous_findings: str = "",
    ) -> dict:
        search_response = self._search.search(query=query, max_results=5)
        formatted_results = self._search.format_results_for_llm(search_response)

        messages = self._build_messages(
            query, formatted_results, conversation_history, previous_findings
        )

        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=2048,
                system=RESEARCH_SYSTEM_PROMPT,
                messages=messages,
            )

            raw_text = response.content[0].text.strip()
            parsed = self._parse_response(raw_text)
            return parsed

        except json.JSONDecodeError:
            logger.warning("Research agent returned non-JSON; wrapping raw text")
            return {
                "research_findings": raw_text if "raw_text" in dir() else formatted_results,
                "confidence_score": 4.0,
                "key_facts": [],
                "sources_used": len(search_response.results),
                "gaps": "Could not parse structured output from LLM.",
            }
        except Exception as exc:
            logger.exception("Research agent call failed")

            if search_response.success and search_response.results:
                return {
                    "research_findings": formatted_results,
                    "confidence_score": 3.0,
                    "key_facts": [],
                    "sources_used": len(search_response.results),
                    "gaps": f"LLM analysis failed ({exc}); returning raw search results.",
                }

            return {
                "research_findings": "",
                "confidence_score": 0.0,
                "key_facts": [],
                "sources_used": 0,
                "gaps": f"Both search and LLM analysis failed: {exc}",
            }

    def _build_messages(
        self,
        query: str,
        search_results: str,
        history: list[dict] | None,
        previous_findings: str,
    ) -> list[dict]:
        parts: list[str] = []

        if history:
            parts.append("Conversation history so far:")
            for msg in history:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if role in ("user", "assistant") and content:
                    label = "User" if role == "user" else "Assistant"
                    parts.append(f"{label}: {content}")
            parts.append("")

        parts.append(f"User Query: {query}\n")
        parts.append(f"Search Results:\n{search_results}")

        if previous_findings:
            parts.append(
                f"\nPrevious Research Findings (from an earlier attempt that was "
                f"deemed insufficient by the validator):\n{previous_findings}\n\n"
                f"Please improve upon the previous findings using the new search results."
            )

        return [{"role": "user", "content": "\n".join(parts)}]

    def _parse_response(self, raw: str) -> dict:
        cleaned = raw
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned.rsplit("```", 1)[0]
        cleaned = cleaned.strip()

        parsed = json.loads(cleaned)

        score = parsed.get("confidence_score", 0)
        try:
            score = float(score)
        except (TypeError, ValueError):
            score = 0.0
        score = max(0.0, min(10.0, score))

        return {
            "research_findings": parsed.get("research_findings", ""),
            "confidence_score": score,
            "key_facts": parsed.get("key_facts", []),
            "sources_used": parsed.get("sources_used", 0),
            "gaps": parsed.get("gaps", ""),
        }
