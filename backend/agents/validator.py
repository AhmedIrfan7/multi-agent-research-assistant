from __future__ import annotations

import json
import logging
from anthropic import Anthropic

from backend.config import settings

logger = logging.getLogger(__name__)

VALIDATOR_SYSTEM_PROMPT = """You are the Validator Agent in a multi-agent business research system.
Your job is to evaluate whether research findings are complete and accurate enough
to answer the user's original question.

You will receive:
1. The user's original query
2. The research findings produced by the Research Agent
3. The Research Agent's self-assessed confidence score
4. The current validation attempt number

Evaluation criteria:
- Relevance: Do the findings directly address the user's question?
- Completeness: Are the key aspects of the question answered?
- Specificity: Are there concrete facts, numbers, or details (not just vague statements)?
- Source quality: Were multiple sources used? Do they appear credible?
- Recency: Is the information reasonably up to date for the query type?

Decide whether the research is "sufficient" or "insufficient".

If insufficient, explain exactly what is missing so the Research Agent can try again
with a more targeted search query. Also suggest a better search query.

You MUST respond with valid JSON only, no other text. Use this exact schema:
{
  "validation_result": "sufficient" or "insufficient",
  "reasoning": "detailed explanation of your assessment",
  "missing_aspects": ["list", "of", "missing", "information"],
  "suggested_search_query": "a better query for the research agent to try (only if insufficient)",
  "quality_score": <number from 0 to 10>
}
"""


class ValidatorAgent:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self._client = Anthropic(api_key=api_key or settings.ANTHROPIC_API_KEY)
        self._model = model or settings.MODEL_NAME

    def validate(
        self,
        original_query: str,
        research_findings: str,
        confidence_score: float,
        attempt_number: int,
        conversation_history: list[dict] | None = None,
    ) -> dict:
        messages = self._build_messages(
            original_query,
            research_findings,
            confidence_score,
            attempt_number,
            conversation_history,
        )

        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=1024,
                system=VALIDATOR_SYSTEM_PROMPT,
                messages=messages,
            )

            raw_text = response.content[0].text.strip()
            parsed = self._parse_response(raw_text)
            return parsed

        except json.JSONDecodeError:
            logger.warning("Validator agent returned non-JSON; defaulting to sufficient")
            return {
                "validation_result": "sufficient",
                "reasoning": "Could not parse validator output; proceeding with synthesis.",
                "missing_aspects": [],
                "suggested_search_query": "",
                "quality_score": 5.0,
            }
        except Exception as exc:
            logger.exception("Validator agent call failed")
            return {
                "validation_result": "sufficient",
                "reasoning": f"Validator error ({exc}); proceeding with available findings.",
                "missing_aspects": [],
                "suggested_search_query": "",
                "quality_score": 5.0,
            }

    def _build_messages(
        self,
        query: str,
        findings: str,
        confidence: float,
        attempt: int,
        history: list[dict] | None,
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
            f"Please validate the following research findings.\n\n"
            f"Original User Query: {query}\n\n"
            f"Research Findings:\n{findings}\n\n"
            f"Research Agent's Confidence Score: {confidence}/10\n"
            f"Validation Attempt: {attempt} of {settings.MAX_VALIDATION_ATTEMPTS}\n\n"
            f"Is this research sufficient to answer the user's query?"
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

        quality = parsed.get("quality_score", 5.0)
        try:
            quality = float(quality)
        except (TypeError, ValueError):
            quality = 5.0
        quality = max(0.0, min(10.0, quality))

        return {
            "validation_result": parsed.get("validation_result", "sufficient"),
            "reasoning": parsed.get("reasoning", ""),
            "missing_aspects": parsed.get("missing_aspects", []),
            "suggested_search_query": parsed.get("suggested_search_query", ""),
            "quality_score": quality,
        }
