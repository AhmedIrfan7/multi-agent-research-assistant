from __future__ import annotations

from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class ResearchState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    current_query: str
    clarity_status: str
    clarification_question: str
    research_findings: str
    confidence_score: float
    validation_result: str
    validation_attempts: int
    final_response: str
    active_agent: str
    agent_trace: list[str]
