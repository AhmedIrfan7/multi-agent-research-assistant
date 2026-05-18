from __future__ import annotations

import logging
from uuid import uuid4
from dataclasses import dataclass, field

from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langgraph.types import Command

from backend.graph.builder import build_research_graph, build_streaming_graph

logger = logging.getLogger(__name__)


@dataclass
class ConversationTurn:
    role: str
    content: str
    agent: str = ""
    is_clarification_request: bool = False


@dataclass
class ConversationResult:
    thread_id: str
    response: str = ""
    needs_clarification: bool = False
    clarification_question: str = ""
    agent_trace: list[str] = field(default_factory=list)
    error: str = ""


class ConversationManager:
    """Manages multi-turn conversations backed by a LangGraph research graph.

    Each conversation gets a unique thread_id. The LangGraph checkpointer
    handles state persistence between turns, so follow-up questions and
    interrupt resumptions work automatically.
    """

    def __init__(self):
        self._graph, self._checkpointer = build_research_graph()
        self._stream_graph, self._stream_checkpointer = build_streaming_graph()
        self._thread_metadata: dict[str, dict] = {}

    def chat(
        self,
        message: str,
        thread_id: str | None = None,
        is_clarification_response: bool = False,
    ) -> ConversationResult:
        if not thread_id:
            thread_id = str(uuid4())

        config = {"configurable": {"thread_id": thread_id}}

        try:
            if is_clarification_response:
                return self._resume_from_interrupt(message, thread_id, config)
            return self._new_message(message, thread_id, config)

        except Exception as exc:
            logger.exception("Conversation error for thread %s", thread_id)
            return ConversationResult(
                thread_id=thread_id,
                error=f"An error occurred while processing your request: {str(exc)}",
            )

    def _new_message(
        self, message: str, thread_id: str, config: dict
    ) -> ConversationResult:
        input_state = {
            "messages": [HumanMessage(content=message)],
            "current_query": message,
            "clarity_status": "pending",
            "clarification_question": "",
            "research_findings": "",
            "confidence_score": 0.0,
            "validation_result": "pending",
            "validation_attempts": 0,
            "final_response": "",
            "active_agent": "",
            "agent_trace": [],
        }

        for event in self._graph.stream(input_state, config, stream_mode="updates"):
            logger.debug("Graph event: %s", list(event.keys()))

        return self._build_result(thread_id, config)

    def _resume_from_interrupt(
        self, message: str, thread_id: str, config: dict
    ) -> ConversationResult:
        for event in self._graph.stream(
            Command(resume=message), config, stream_mode="updates"
        ):
            logger.debug("Resume event: %s", list(event.keys()))

        return self._build_result(thread_id, config)

    def _build_result(self, thread_id: str, config: dict) -> ConversationResult:
        snapshot = self._graph.get_state(config)
        values = snapshot.values

        if snapshot.next:
            interrupt_value = ""
            if snapshot.tasks:
                for task in snapshot.tasks:
                    if hasattr(task, "interrupts") and task.interrupts:
                        interrupt_value = task.interrupts[0].value
                        break

            return ConversationResult(
                thread_id=thread_id,
                needs_clarification=True,
                clarification_question=str(interrupt_value),
                agent_trace=values.get("agent_trace", []),
            )

        return ConversationResult(
            thread_id=thread_id,
            response=values.get("final_response", ""),
            agent_trace=values.get("agent_trace", []),
        )

    def chat_stream(
        self,
        message: str,
        thread_id: str | None = None,
        is_clarification_response: bool = False,
    ):
        """Generator that yields SSE-formatted events.

        Runs clarity/research/validator normally, then streams
        the synthesis response chunk by chunk.
        """
        from backend.graph.nodes import _extract_history, _get_synthesis

        if not thread_id:
            thread_id = str(uuid4())

        config = {"configurable": {"thread_id": thread_id}}

        try:
            if is_clarification_response:
                for event in self._stream_graph.stream(
                    Command(resume=message), config, stream_mode="updates"
                ):
                    for node_name in event:
                        if node_name != "__interrupt__":
                            yield {"type": "agent", "agent": node_name, "thread_id": thread_id}
            else:
                input_state = {
                    "messages": [HumanMessage(content=message)],
                    "current_query": message,
                    "clarity_status": "pending",
                    "clarification_question": "",
                    "research_findings": "",
                    "confidence_score": 0.0,
                    "validation_result": "pending",
                    "validation_attempts": 0,
                    "final_response": "",
                    "active_agent": "",
                    "agent_trace": [],
                }

                for event in self._stream_graph.stream(
                    input_state, config, stream_mode="updates"
                ):
                    for node_name in event:
                        if node_name != "__interrupt__":
                            yield {"type": "agent", "agent": node_name, "thread_id": thread_id}

            snapshot = self._stream_graph.get_state(config)
            values = snapshot.values

            if snapshot.next and "synthesis" in snapshot.next:
                query = values.get("current_query", "")
                findings = values.get("research_findings", "")
                history = _extract_history(values.get("messages", []))
                agent_trace = values.get("agent_trace", []) + ["synthesis"]

                yield {"type": "agent", "agent": "synthesis", "thread_id": thread_id}

                full_text = []
                for chunk in _get_synthesis().synthesize_stream(
                    query=query,
                    research_findings=findings,
                    conversation_history=history,
                ):
                    full_text.append(chunk)
                    yield {"type": "chunk", "content": chunk}

                complete_response = "".join(full_text)

                self._stream_graph.update_state(
                    config,
                    {
                        "final_response": complete_response,
                        "active_agent": "synthesis",
                        "agent_trace": agent_trace,
                        "messages": [AIMessage(content=complete_response)],
                    },
                    as_node="synthesis",
                )

                yield {
                    "type": "done",
                    "thread_id": thread_id,
                    "agent_trace": agent_trace,
                }

            elif snapshot.next:
                interrupt_value = ""
                if snapshot.tasks:
                    for task in snapshot.tasks:
                        if hasattr(task, "interrupts") and task.interrupts:
                            interrupt_value = task.interrupts[0].value
                            break

                yield {
                    "type": "clarification",
                    "thread_id": thread_id,
                    "question": str(interrupt_value),
                    "agent_trace": values.get("agent_trace", []),
                }
            else:
                yield {
                    "type": "done",
                    "thread_id": thread_id,
                    "response": values.get("final_response", ""),
                    "agent_trace": values.get("agent_trace", []),
                }

        except Exception as exc:
            logger.exception("Stream error for thread %s", thread_id)
            yield {
                "type": "error",
                "thread_id": thread_id,
                "message": f"An error occurred: {str(exc)}",
            }

    def get_history(self, thread_id: str) -> list[ConversationTurn]:
        config = {"configurable": {"thread_id": thread_id}}

        try:
            snapshot = self._graph.get_state(config)
            if not snapshot or not snapshot.values:
                return []

            messages = snapshot.values.get("messages", [])
            turns: list[ConversationTurn] = []

            for msg in messages:
                if isinstance(msg, HumanMessage):
                    turns.append(ConversationTurn(role="user", content=msg.content))
                elif isinstance(msg, AIMessage):
                    turns.append(
                        ConversationTurn(role="assistant", content=msg.content)
                    )

            return turns

        except Exception as exc:
            logger.exception("Failed to get history for thread %s", thread_id)
            return []
