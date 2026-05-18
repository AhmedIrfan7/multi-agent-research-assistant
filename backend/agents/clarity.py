from __future__ import annotations

import json
import logging
from anthropic import Anthropic

from backend.config import settings

logger = logging.getLogger(__name__)

CLARITY_SYSTEM_PROMPT = """You are the Clarity Agent in a multi-agent research system.
Your sole job is to evaluate whether a user's query is clear and specific enough
for a research agent to act on.

Evaluation criteria:
1. Does the query mention a specific company, organization, or identifiable entity?
2. Is the intent of the query understandable (what information is the user seeking)?
3. If this is a follow-up question, does the conversation history provide enough
   context to understand what entity or topic the user is referring to?

IMPORTANT: Follow-up questions like "What about their competitors?" or "Tell me more
about the CEO" are CLEAR if previous messages already established which company is
being discussed. Use the conversation history to resolve references like "they",
"their", "the company", "it", etc.

You MUST respond with valid JSON only, no other text. Use this exact schema:
{
  "clarity_status": "clear" or "needs_clarification",
  "reasoning": "brief explanation of your assessment",
  "clarification_question": "question to ask the user (only if needs_clarification)",
  "resolved_query": "the full, self-contained query with all references resolved (only if clear)"
}
"""


class ClarityAgent:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self._client = Anthropic(api_key=api_key or settings.ANTHROPIC_API_KEY)
        self._model = model or settings.MODEL_NAME

    def evaluate(
        self, query: str, conversation_history: list[dict] | None = None
    ) -> dict:
        messages = self._build_messages(query, conversation_history)

        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=512,
                system=CLARITY_SYSTEM_PROMPT,
                messages=messages,
            )

            raw_text = response.content[0].text.strip()
            parsed = self._parse_response(raw_text)
            return parsed

        except json.JSONDecodeError:
            logger.warning("Clarity agent returned non-JSON; treating as clear")
            return {
                "clarity_status": "clear",
                "reasoning": "Could not parse LLM output; defaulting to clear.",
                "clarification_question": "",
                "resolved_query": query,
            }
        except Exception as exc:
            logger.exception("Clarity agent call failed")
            return {
                "clarity_status": "clear",
                "reasoning": f"Agent error ({exc}); defaulting to clear to avoid blocking.",
                "clarification_question": "",
                "resolved_query": query,
            }

    def _build_messages(
        self, query: str, history: list[dict] | None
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

        parts.append(
            f"Evaluate the following query for clarity and specificity.\n\n"
            f"User Query: {query}"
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

        return {
            "clarity_status": parsed.get("clarity_status", "clear"),
            "reasoning": parsed.get("reasoning", ""),
            "clarification_question": parsed.get("clarification_question", ""),
            "resolved_query": parsed.get("resolved_query", ""),
        }
