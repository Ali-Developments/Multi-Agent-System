"""LangGraph workflow for the Project Manager Agent.

Topology:
    START -> gather_context
      |-- (missing requirements on session_created) -> missing_requirements_reply -> END
      '-- (normal) -> plan_and_reason -> validate_decision
            |-- (validation problems & not yet repaired) -> repair_decision -> validate_decision -> finalize_output -> END
            '-- (valid) -> finalize_output -> END

The workflow invokes at most one primary LLM call (zero when requirements are missing on
onboarding) and at most one repair call, then persists onboarding tasks only through the
authorized ``services.create_task(title, priority)`` capability.
"""

import json
import logging
import traceback
from collections.abc import AsyncIterator
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from agents.pm import prompts
from agents.pm.planning import build_pm_frame
from agents.pm.schemas import PMDecision, PMFrame
from agents.pm.validation import (
    finalize,
    find_problems,
    has_reasoning_tags,
    missing_requirements_outcome,
)
from core.contracts import AgentRequest, AgentResult, AgentStreamEvent, PMOutput, ProposedEvent

log = logging.getLogger(__name__)
HISTORY_LIMIT = 12


def _default_llm():
    from services.llm_factory import build_llm  # lazy so tests run without env keys

    return build_llm().bind(response_format={"type": "json_object"})


# Tests replace this with a deterministic scripted LLM double; production uses configured Groq/OpenAI.
llm_factory = _default_llm


class PMState(TypedDict, total=False):
    request: AgentRequest
    services: Any
    frame: PMFrame
    history: list[dict[str, Any]]
    prompt_messages: list[Any]
    raw_response: str
    decision: PMDecision | None
    problems: list[str]
    repair_attempted: bool
    output: PMOutput
    proposed_events: list[ProposedEvent]


def _extract_content(message: Any) -> str:
    content = getattr(message, "content", message)
    if isinstance(content, list):
        content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return str(content)


def _parse_decision(raw: str) -> PMDecision:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        idx = text.find("{")
        if idx != -1:
            text = text[idx:]
    return PMDecision.model_validate_json(text)


def build_prompt_input(request: AgentRequest, frame: PMFrame, history: list[dict[str, Any]]) -> str:
    return json.dumps(
        {
            "authorized_context": frame.to_prompt_dict(),
            "history": history[-HISTORY_LIMIT:],
            "user_message": request.message,
        },
        ensure_ascii=False,
    )


def build_pm_graph():
    """Compile the bounded PM LangGraph state machine."""

    async def gather_context(state: PMState) -> dict[str, Any]:
        frame, history = build_pm_frame(state["request"], state["services"])
        return {"frame": frame, "history": history, "repair_attempted": False}

    def route_after_context(state: PMState) -> str:
        frame = state["frame"]
        if frame.event_type == "session_created" and frame.missing_requirements:
            return "missing_requirements_reply"
        return "plan_and_reason"

    async def missing_requirements_reply(state: PMState) -> dict[str, Any]:
        output, events = missing_requirements_outcome(state["frame"])
        return {"output": output, "proposed_events": events}

    async def plan_and_reason(state: PMState) -> dict[str, Any]:
        from langchain_core.messages import HumanMessage, SystemMessage

        frame = state["frame"]
        request = state["request"]
        system_msg = SystemMessage(content=prompts.system_prompt(frame.mode))
        human_msg = HumanMessage(
            content=build_prompt_input(request, frame, state.get("history") or [])
            + "\n\n"
            + prompts.decision_instructions(PMDecision.model_json_schema())
        )
        prompt_messages = [system_msg, human_msg]
        llm = llm_factory()
        raw = _extract_content(await llm.ainvoke(prompt_messages))
        return {"prompt_messages": prompt_messages, "raw_response": raw}

    def validate_decision(state: PMState) -> dict[str, Any]:
        frame = state["frame"]
        raw = state.get("raw_response") or ""
        try:
            decision = _parse_decision(raw)
            problems = find_problems(decision, frame)
            return {"decision": decision, "problems": problems}
        except (ValidationError, ValueError) as err:
            return {
                "decision": None,
                "problems": [f"Invalid JSON for PMDecision schema: {str(err)[:500]}"],
            }

    def route_after_validation(state: PMState) -> str:
        if state.get("problems") and not state.get("repair_attempted"):
            return "repair_decision"
        return "finalize_output"

    async def repair_decision(state: PMState) -> dict[str, Any]:
        from langchain_core.messages import AIMessage, HumanMessage

        llm = llm_factory()
        repair_messages = list(state["prompt_messages"]) + [
            AIMessage(content=state.get("raw_response") or ""),
            HumanMessage(content=prompts.repair_instructions(state.get("problems") or [])),
        ]
        repaired_raw = _extract_content(await llm.ainvoke(repair_messages))
        if has_reasoning_tags(repaired_raw):
            raise ValueError("Reasoning in public output")
        return {"decision": None, "repair_attempted": True, "raw_response": repaired_raw}

    def finalize_output(state: PMState) -> dict[str, Any]:
        decision = state.get("decision")
        if decision is None:
            raise ValueError("PM decision failed schema validation")
        frame = state["frame"]
        remaining_problems = state.get("problems") or []
        if remaining_problems and state.get("repair_attempted"):
            log.warning(
                "PM repair left %d validation issue(s) in mode=%s; enforcing deterministic fallbacks",
                len(remaining_problems),
                frame.mode,
            )
        output, events = finalize(decision, frame)
        if (
            frame.event_type == "session_created"
            and not frame.missing_requirements
            and not frame.task_already_exists_for_onboarding
        ):
            if not output.task_title:
                raise ValueError("PM did not produce an actionable task title")
            state["services"].create_task(output.task_title, output.priority)
        return {"output": output, "proposed_events": events}

    builder = StateGraph(PMState)
    builder.add_node("gather_context", gather_context)
    builder.add_node("missing_requirements_reply", missing_requirements_reply)
    builder.add_node("plan_and_reason", plan_and_reason)
    builder.add_node("validate_decision", validate_decision)
    builder.add_node("repair_decision", repair_decision)
    builder.add_node("finalize_output", finalize_output)

    builder.add_edge(START, "gather_context")
    builder.add_conditional_edges(
        "gather_context",
        route_after_context,
        {
            "missing_requirements_reply": "missing_requirements_reply",
            "plan_and_reason": "plan_and_reason",
        },
    )
    builder.add_edge("missing_requirements_reply", END)
    builder.add_edge("plan_and_reason", "validate_decision")
    builder.add_conditional_edges(
        "validate_decision",
        route_after_validation,
        {
            "repair_decision": "repair_decision",
            "finalize_output": "finalize_output",
        },
    )
    builder.add_edge("repair_decision", "validate_decision")
    builder.add_edge("finalize_output", END)

    return builder.compile()


async def run_pm_graph(request: AgentRequest, services: Any) -> AgentResult:
    """Execute the PM LangGraph workflow once and return a validated ``AgentResult``."""
    graph = build_pm_graph()
    final_state = await graph.ainvoke(
        {"request": request, "services": services},
        {"recursion_limit": 12},
    )
    output: PMOutput = final_state["output"]
    if has_reasoning_tags(output.reply) or has_reasoning_tags(output.task_title or ""):
        raise ValueError("Reasoning in public output")
    events: list[ProposedEvent] = final_state.get("proposed_events") or []
    return AgentResult(
        request_id=request.request_id,
        agent_role="pm",
        status="success",
        reply=output.reply,
        structured_data=output.model_dump(mode="json"),
        proposed_events=events,
        evidence_references=output.evidence,
    )


async def stream_pm(request: AgentRequest, services: Any) -> AsyncIterator[AgentStreamEvent]:
    """Stream validated buffered PM output or emit a safe terminal error event."""
    try:
        result = await run_pm_graph(request, services)
        yield AgentStreamEvent(type="text_delta", text=result.reply)
        yield AgentStreamEvent(type="final", result=result)
    except Exception as exc:  # noqa: BLE001 - Cancellation propagates; safe error without credential leaks
        log.error(
            "PM agent failed: %s; locations=%s",
            type(exc).__name__,
            [(frame.name, frame.lineno) for frame in traceback.extract_tb(exc.__traceback__)],
        )
        body = getattr(exc, "body", {})
        if isinstance(body, dict):
            detail = body.get("error", body)
            if isinstance(detail, dict):
                log.error("Provider error code: %s", detail.get("code"))
        yield AgentStreamEvent(type="error", error="agent_execution_failed")
