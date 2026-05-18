from __future__ import annotations

import logging
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import interrupt

from backend.agents.clarity import ClarityAgent
from backend.agents.research import ResearchAgent
from backend.agents.validator import ValidatorAgent
from backend.agents.synthesis import SynthesisAgent
from backend.config import settings

logger = logging.getLogger(__name__)

_clarity_agent = None
_research_agent = None
_validator_agent = None
_synthesis_agent = None


def _get_clarity():
    global _clarity_agent
    if _clarity_agent is None:
        _clarity_agent = ClarityAgent()
    return _clarity_agent


def _get_research():
    global _research_agent
    if _research_agent is None:
        _research_agent = ResearchAgent()
    return _research_agent


def _get_validator():
    global _validator_agent
    if _validator_agent is None:
        _validator_agent = ValidatorAgent()
    return _validator_agent


def _get_synthesis():
    global _synthesis_agent
    if _synthesis_agent is None:
        _synthesis_agent = SynthesisAgent()
    return _synthesis_agent


def _extract_history(messages: list) -> list[dict]:
    history = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            history.append({"role": "user", "content": msg.content})
        elif isinstance(msg, AIMessage):
            history.append({"role": "assistant", "content": msg.content})
    return history


def clarity_node(state: dict) -> dict:
    logger.info("Clarity Agent: evaluating query clarity")
    query = state.get("current_query", "")
    history = _extract_history(state.get("messages", []))

    result = _get_clarity().evaluate(query=query, conversation_history=history)

    updates = {
        "clarity_status": result["clarity_status"],
        "clarification_question": result.get("clarification_question", ""),
        "active_agent": "clarity",
        "agent_trace": state.get("agent_trace", []) + ["clarity"],
    }

    if result["clarity_status"] == "clear" and result.get("resolved_query"):
        updates["current_query"] = result["resolved_query"]

    return updates


def human_clarification_node(state: dict) -> dict:
    """Interrupt the graph and ask the user for clarification.

    When this node runs, LangGraph pauses execution and returns
    the clarification question to the caller. After the user responds,
    the graph resumes and this function receives the user's answer
    via the interrupt() return value.
    """
    question = state.get("clarification_question", "Could you please be more specific?")
    logger.info("Interrupting for clarification: %s", question)

    user_response = interrupt(question)

    logger.info("User clarification received: %s", user_response)

    return {
        "current_query": user_response,
        "clarity_status": "pending",
        "clarification_question": "",
        "active_agent": "clarity",
        "messages": [HumanMessage(content=user_response)],
    }


def research_node(state: dict) -> dict:
    logger.info("Research Agent: searching for information")
    query = state.get("current_query", "")
    history = _extract_history(state.get("messages", []))
    previous = state.get("research_findings", "")

    result = _get_research().research(
        query=query,
        conversation_history=history,
        previous_findings=previous,
    )

    return {
        "research_findings": result["research_findings"],
        "confidence_score": result["confidence_score"],
        "active_agent": "research",
        "agent_trace": state.get("agent_trace", []) + ["research"],
    }


def validator_node(state: dict) -> dict:
    logger.info("Validator Agent: assessing research quality")
    query = state.get("current_query", "")
    findings = state.get("research_findings", "")
    confidence = state.get("confidence_score", 0.0)
    attempts = state.get("validation_attempts", 0) + 1
    history = _extract_history(state.get("messages", []))

    result = _get_validator().validate(
        original_query=query,
        research_findings=findings,
        confidence_score=confidence,
        attempt_number=attempts,
        conversation_history=history,
    )

    updates: dict = {
        "validation_result": result["validation_result"],
        "validation_attempts": attempts,
        "active_agent": "validator",
        "agent_trace": state.get("agent_trace", []) + ["validator"],
    }

    if (
        result["validation_result"] == "insufficient"
        and result.get("suggested_search_query")
        and attempts < settings.MAX_VALIDATION_ATTEMPTS
    ):
        updates["current_query"] = result["suggested_search_query"]

    return updates


def synthesis_node(state: dict) -> dict:
    logger.info("Synthesis Agent: generating final response")
    query = state.get("current_query", "")
    findings = state.get("research_findings", "")
    history = _extract_history(state.get("messages", []))

    response_text = _get_synthesis().synthesize(
        query=query,
        research_findings=findings,
        conversation_history=history,
    )

    return {
        "final_response": response_text,
        "active_agent": "synthesis",
        "agent_trace": state.get("agent_trace", []) + ["synthesis"],
        "messages": [AIMessage(content=response_text)],
    }
