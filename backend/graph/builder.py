from __future__ import annotations

import logging
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from backend.graph.state import ResearchState
from backend.graph.nodes import (
    clarity_node,
    human_clarification_node,
    research_node,
    validator_node,
    synthesis_node,
)
from backend.config import settings

logger = logging.getLogger(__name__)


def route_after_clarity(state: dict) -> str:
    """Route based on clarity assessment.

    If the query needs clarification, go to the human interrupt node.
    Otherwise proceed to research.
    """
    status = state.get("clarity_status", "clear")
    if status == "needs_clarification":
        logger.info("Routing: clarity -> human_clarification (query is ambiguous)")
        return "human_clarification"
    logger.info("Routing: clarity -> research (query is clear)")
    return "research"


def route_after_research(state: dict) -> str:
    """Route based on research confidence score.

    High confidence (>= threshold) goes directly to synthesis.
    Low confidence goes through validation first.
    """
    score = state.get("confidence_score", 0.0)
    threshold = settings.CONFIDENCE_THRESHOLD

    if score >= threshold:
        logger.info(
            "Routing: research -> synthesis (confidence %.1f >= %.1f)",
            score,
            threshold,
        )
        return "synthesis"

    logger.info(
        "Routing: research -> validator (confidence %.1f < %.1f)",
        score,
        threshold,
    )
    return "validator"


def route_after_validator(state: dict) -> str:
    """Route based on validation result.

    If research is sufficient, proceed to synthesis.
    If insufficient and under the retry limit, loop back to research.
    If max attempts reached, proceed to synthesis with whatever we have.
    """
    result = state.get("validation_result", "sufficient")
    attempts = state.get("validation_attempts", 0)
    max_attempts = settings.MAX_VALIDATION_ATTEMPTS

    if result == "sufficient":
        logger.info("Routing: validator -> synthesis (research is sufficient)")
        return "synthesis"

    if attempts < max_attempts:
        logger.info(
            "Routing: validator -> research (attempt %d/%d, retrying)",
            attempts,
            max_attempts,
        )
        return "research"

    logger.info(
        "Routing: validator -> synthesis (max attempts %d reached)",
        max_attempts,
    )
    return "synthesis"


def _build_workflow() -> StateGraph:
    """Build the shared workflow definition used by both graph variants."""
    workflow = StateGraph(ResearchState)

    workflow.add_node("clarity", clarity_node)
    workflow.add_node("human_clarification", human_clarification_node)
    workflow.add_node("research", research_node)
    workflow.add_node("validator", validator_node)
    workflow.add_node("synthesis", synthesis_node)

    workflow.add_edge(START, "clarity")

    workflow.add_conditional_edges(
        "clarity",
        route_after_clarity,
        {
            "human_clarification": "human_clarification",
            "research": "research",
        },
    )

    workflow.add_edge("human_clarification", "clarity")

    workflow.add_conditional_edges(
        "research",
        route_after_research,
        {
            "synthesis": "synthesis",
            "validator": "validator",
        },
    )

    workflow.add_conditional_edges(
        "validator",
        route_after_validator,
        {
            "synthesis": "synthesis",
            "research": "research",
        },
    )

    workflow.add_edge("synthesis", END)
    return workflow


def build_research_graph() -> tuple:
    """Compile the standard (non-streaming) graph."""
    workflow = _build_workflow()
    checkpointer = MemorySaver()
    compiled = workflow.compile(checkpointer=checkpointer)
    logger.info("Research graph compiled successfully")
    return compiled, checkpointer


def build_streaming_graph() -> tuple:
    """Compile a graph that pauses before synthesis for streaming."""
    workflow = _build_workflow()
    checkpointer = MemorySaver()
    compiled = workflow.compile(
        checkpointer=checkpointer,
        interrupt_before=["synthesis"],
    )
    logger.info("Streaming research graph compiled successfully")
    return compiled, checkpointer
