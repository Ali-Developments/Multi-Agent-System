"""Bounded Client Agent pipeline.

context retrieval -> single LLM decision (intent + interpretation + reply + optional proposal)
-> deterministic validation -> at most one repair call -> deterministic hard fixes -> AgentResult.

A plain async pipeline is used instead of an internal LangGraph subgraph: the Client has no tools
and only one optional repair branch, so a graph would add nodes without adding behaviour. The
Client is still dispatched inside the shared LangGraph ``direct_graph`` / ``onboard`` workflows.
"""

import json
import logging
import traceback

from pydantic import ValidationError

from agents.client import prompts
from agents.client.requirements import build_catalog, business_view
from agents.client.schemas import ClientDecision
from agents.client.validation import finalize, find_problems, language_for
from core.contracts import AgentResult, AgentStreamEvent

log = logging.getLogger(__name__)
HISTORY_LIMIT = 12


def _default_llm():
    from services.llm_factory import build_llm  # lazy: keeps pure modules importable in tests

    return build_llm().bind(response_format={"type": "json_object"})


# Tests replace this with a controlled fixture; production always uses the configured provider.
llm_factory = _default_llm


def _messages(system: str, human: str):
    from langchain_core.messages import HumanMessage, SystemMessage

    return [SystemMessage(content=system), HumanMessage(content=human)]


def _content(message) -> str:
    content = getattr(message, "content", message)
    if isinstance(content, list):  # some providers return content parts
        content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return str(content)


def _parse(raw: str) -> ClientDecision:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{") :]
    return ClientDecision.model_validate_json(text)


def build_input(request, context, history, catalog) -> str:
    return json.dumps(
        {
            "authorized_context": business_view(context),
            "approved_requirement_catalog": catalog.for_prompt(),
            "requirement_version": catalog.latest_version,
            "history": history[-HISTORY_LIMIT:],
            "channel": request.channel,
            "event_type": request.event_type,
            "user_message": request.message,
        },
        ensure_ascii=False,
    )


async def decide(request, context, history, catalog) -> ClientDecision:
    from langchain_core.messages import AIMessage, HumanMessage

    llm = llm_factory()
    messages = _messages(
        prompts.system_prompt(),
        build_input(request, context, history, catalog)
        + "\n\n"
        + prompts.decision_instructions(ClientDecision.model_json_schema()),
    )
    first = _content(await llm.ainvoke(messages))
    try:
        decision = _parse(first)
        problems = find_problems(decision, catalog, request.event_type)
    except (ValidationError, ValueError) as err:
        decision, problems = None, [f"Invalid JSON for the schema: {str(err)[:600]}"]
    if not problems:
        return decision
    # Exactly one repair attempt; afterwards deterministic hard fixes apply in finalize().
    repair = messages + [
        AIMessage(content=first),
        HumanMessage(content=prompts.repair_instructions(problems)),
    ]
    return _parse(_content(await llm.ainvoke(repair)))


async def run_pipeline(request, services):
    context = services.context()
    history = services.history()
    catalog = build_catalog(context)
    decision = await decide(request, context, history, catalog)
    output, events = finalize(
        decision,
        catalog,
        event_type=request.event_type,
        channel=request.channel,
        language=language_for(request.channel, request.message),
        allowed_evidence=list(services.evidence),
        request_id=str(request.request_id),
    )
    structured = output.model_dump(mode="json")
    return AgentResult(
        request_id=request.request_id,
        agent_role="client",
        status="success",
        reply=output.reply,
        structured_data=structured,
        proposed_events=events,
        evidence_references=output.evidence,
    )


async def stream_client(request, services):
    try:
        result = await run_pipeline(request, services)
        # Validated output is buffered: internal tokens never reach public text or TTS.
        yield AgentStreamEvent(type="text_delta", text=result.reply)
        yield AgentStreamEvent(type="final", result=result)
    except Exception as exc:
        # Cancellation (BaseException) propagates. Provider errors may contain credentials,
        # so only the exception type and code locations are logged.
        log.error(
            "Client agent failed: %s; locations=%s",
            type(exc).__name__,
            [(f.name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)],
        )
        yield AgentStreamEvent(type="error", error="agent_execution_failed")
