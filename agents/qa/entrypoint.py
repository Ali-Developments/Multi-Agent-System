import logging
from collections.abc import AsyncIterator

from agents.qa.prompts import PROMPT, review_brief
from agents.qa.validation import ReviewFrame, content_signals, criteria_from_context, validate_qa_output
from core.contracts import AgentRequest, AgentResult, AgentStreamEvent
from services.agent_runtime import consume, stream_agent
from services.agent_services import AgentServices

log = logging.getLogger(__name__)


def build_frame(request: AgentRequest, services: AgentServices) -> ReviewFrame:
    """Collect server-owned facts through authorized services only."""
    context = services.context()
    criteria, version = criteria_from_context(context)
    frame = ReviewFrame(criteria=criteria, requirement_version=version)
    sub = services.submission_content()
    if not sub:
        return frame
    task = next((t for t in context.get("tasks", []) if t["id"] == str(request.task_id)), None)
    pages = (sub.get("extraction_metadata") or {}).get("pages") or []
    frame.submission_id = sub["submission_id"]
    frame.submission_type = sub["submission_type"]
    frame.attempt_number = sub["attempt_number"]
    frame.submission_requirements_version = sub["requirements_version"]
    frame.extraction_status = sub["extraction_status"]
    frame.unverified_pages = [p["page_number"] for p in pages if p.get("status") == "image_only_unverified"]
    frame.is_latest_attempt = bool(task) and task["latest_submission_id"] == sub["submission_id"]
    frame.signals = content_signals(sub.get("content") or "")
    return frame


def _finalize(event: AgentStreamEvent, frame: ReviewFrame) -> AgentStreamEvent:
    result = event.result
    data, notes = validate_qa_output(
        result.structured_data, frame, [e.model_dump(mode="json") for e in result.evidence_references]
    )
    if notes:
        log.info("QA validation adjustments: %s", notes)
    fixed = AgentResult(
        request_id=result.request_id,
        agent_role="qa",
        status="success",
        reply=data["reply"],
        structured_data=data,
        evidence_references=result.evidence_references,
    )
    return AgentStreamEvent(type="final", result=fixed)


async def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]:
    if request.target_agent != "qa":
        raise ValueError("Role mismatch")
    if request.event_type != "submission_review":
        # Consultation: advisory only, never an official verdict.
        async for event in stream_agent(request, services, PROMPT):
            yield event
        return
    try:
        frame = build_frame(request, services)
    except Exception as exc:  # noqa: BLE001 - authorization or lookup failure: fail closed, no partial review
        log.error("QA frame failed: %s", type(exc).__name__)
        yield AgentStreamEvent(type="error", error="agent_execution_failed")
        return
    async for event in stream_agent(request, services, PROMPT + review_brief(frame)):
        if event.type == "text_delta":
            continue  # buffered: only the validated reply is public
        if event.type == "final":
            event = _finalize(event, frame)
            yield AgentStreamEvent(type="text_delta", text=event.result.reply)
        yield event


async def run(request: AgentRequest, services: AgentServices) -> AgentResult:
    return await consume(stream(request, services), request)
