from __future__ import annotations

import logging
from anthropic import Anthropic

from backend.config import settings

logger = logging.getLogger(__name__)

SYNTHESIS_SYSTEM_PROMPT = """You are the Synthesis Agent in a multi-agent business research system.
Your job is to take raw research findings and produce a polished, well-structured
summary that directly answers the user's question.

Guidelines:
- Lead with a direct answer to the user's question in the first sentence.
- Organize information with clear section headers using markdown.
- Include specific facts, figures, and dates when available.
- Cite the nature of sources (e.g., "according to recent news reports").
- If the research has gaps, acknowledge them honestly at the end.
- Keep the tone professional but accessible.
- Preserve context from the conversation history so your response feels natural
  in the flow of the conversation.
- For follow-up questions, do not repeat information already shared. Focus on
  the new aspects being asked about.

Structure your response as a natural, readable markdown document. Do NOT wrap it in
JSON. Just write the response text directly.
"""


class SynthesisAgent:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self._client = Anthropic(api_key=api_key or settings.ANTHROPIC_API_KEY)
        self._model = model or settings.MODEL_NAME

    def synthesize(
        self,
        query: str,
        research_findings: str,
        conversation_history: list[dict] | None = None,
    ) -> str:
        messages = self._build_messages(query, research_findings, conversation_history)

        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=3000,
                system=SYNTHESIS_SYSTEM_PROMPT,
                messages=messages,
            )

            return response.content[0].text.strip()

        except Exception as exc:
            logger.exception("Synthesis agent call failed")
            return self._fallback_response(query, research_findings, str(exc))

    def synthesize_stream(
        self,
        query: str,
        research_findings: str,
        conversation_history: list[dict] | None = None,
    ):
        """Generator that yields text chunks as the LLM produces them."""
        messages = self._build_messages(query, research_findings, conversation_history)

        try:
            with self._client.messages.stream(
                model=self._model,
                max_tokens=3000,
                system=SYNTHESIS_SYSTEM_PROMPT,
                messages=messages,
            ) as stream:
                for text in stream.text_stream:
                    yield text

        except Exception as exc:
            logger.exception("Synthesis streaming failed")
            yield self._fallback_response(query, research_findings, str(exc))

    def _build_messages(
        self,
        query: str,
        findings: str,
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
            f"Please synthesize the following research into a clear, structured "
            f"response for the user.\n\n"
            f"User's Question: {query}\n\n"
            f"Research Findings:\n{findings}\n\n"
            f"Create a well-organized response that directly answers the question."
        )

        return [{"role": "user", "content": "\n".join(parts)}]

    def _fallback_response(self, query: str, findings: str, error: str) -> str:
        if findings:
            return (
                f"## Research Results\n\n"
                f"Here is what I found regarding your query about: {query}\n\n"
                f"{findings}\n\n"
                f"*Note: The synthesis step encountered an issue, so these are "
                f"the unprocessed research findings.*"
            )
        return (
            f"I was unable to generate a complete response for your query: {query}\n\n"
            f"The synthesis step encountered an error: {error}\n\n"
            f"Please try rephrasing your question or asking about a specific aspect."
        )
