from uuid import UUID, uuid4, uuid5
import hashlib
import json
import logging
from pathlib import Path
from sqlalchemy import select
from langgraph.graph import StateGraph, START, END
from core.state import WorkplaceState
from core.contracts import AgentRequest, AgentResult, PMOutput
from core.policies import completion_allowed, validate_task_transition
from core.config import settings
from database.connection import transaction
from database.models import (
    Session,
    Task,
    Requirement,
    Submission,
    TestRun,
    Review,
    Evaluation,
    Scenario,
    SkillProfile,
    PrivateArtifact,
    Message,
    now,
)
from services import interview as interview_service
from services.agent_services import AgentServices
from services.github_service import GitHub
from services.evaluation_service import assess
from sandbox.runner import Runner

log = logging.getLogger(__name__)


def pm_kickoff_request_id(session_id: UUID) -> UUID:
    """Return a deterministic request_id for a session's PM onboarding kickoff message."""
    return uuid5(session_id, "pm:session_created")


def _pm_debrief_request_id(submission_id: UUID) -> UUID:
    """Return a deterministic request_id for a submission's PM debrief message."""
    return uuid5(submission_id, "pm:submission_review")


def _get_pm_system_message(session_id: UUID, request_id: UUID) -> Message | None:
    with transaction() as db:
        return db.scalar(
            select(Message).where(
                Message.session_id == session_id,
                Message.request_id == request_id,
                Message.agent_role == "pm",
                Message.sender == "assistant",
            )
        )


def _save_pm_system_message(session_id: UUID, request_id: UUID, content: str) -> None:
    with transaction() as db:
        already_saved = db.scalar(
            select(Message).where(
                Message.request_id == request_id,
                Message.sender == "assistant",
            )
        )
        if already_saved is None:
            db.add(
                Message(
                    session_id=session_id,
                    request_id=request_id,
                    conversation_id=session_id,
                    agent_role="pm",
                    sender="assistant",
                    channel="system",
                    content=content,
                    delivery_status="generated",
                )
            )


async def _run_pm_debrief(session_id: UUID, task_id: UUID, submission_id: UUID, registry) -> tuple[str, str | None]:
    """Invoke PM for submission review once and persist a single session debrief message."""
    debrief_request_id = _pm_debrief_request_id(submission_id)
    existing = _get_pm_system_message(session_id, debrief_request_id)
    if existing is not None:
        return "success", existing.content

    try:
        pm_result = await workflow_agent(
            "pm",
            session_id,
            registry,
            task_id=task_id,
            submission_id=submission_id,
            request_id=debrief_request_id,
            message="Synthesize the QA and Senior review outcomes and communicate the resulting task status to the developer.",
        )
    except Exception as exc:  # noqa: BLE001 - Preserve authoritative QA/Senior outcome cleanly
        log.warning("PM submission_review debrief failed: %s", type(exc).__name__)
        return "error", None

    if pm_result.status != "success" or not (pm_result.reply or "").strip():
        log.warning("PM submission_review debrief returned unsuccessful or empty output")
        return "error", None

    _save_pm_system_message(session_id, debrief_request_id, pm_result.reply)
    return "success", pm_result.reply


def direct_graph(request, services, registry):
    async def dispatch(state):
        result = await registry.get(request.target_agent).run(request, services)
        return {"result": result}

    # Result lives only in this short execution; durable history belongs to PostgreSQL.
    class DirectState(WorkplaceState):
        result: object

    builder = StateGraph(DirectState)
    builder.add_node("selected_agent", dispatch)
    builder.add_edge(START, "selected_agent")
    builder.add_edge("selected_agent", END)
    return builder.compile()


async def workflow_agent(
    role,
    session_id,
    registry,
    *,
    task_id=None,
    submission_id=None,
    event="submission_review",
    message="Perform your role for this authorized workflow event.",
    request_id=None,
):
    with transaction() as db:
        session = db.get(Session, session_id)
    request = AgentRequest(
        request_id=request_id or uuid4(),
        session_id=session.id,
        user_id=session.user_id,
        target_agent=role,
        project_id=session.project_id,
        scenario_id=session.scenario_id,
        task_id=task_id,
        conversation_id=session.id,
        correlation_id=uuid4(),
        channel="system",
        event_type=event,
        message=message,
        payload={"submission_id": str(submission_id)} if submission_id else {},
    )
    result = await registry.get(role).run(request, AgentServices(request))
    if result.status != "success":
        raise RuntimeError(result.error)
    return result


async def onboard(session_id, registry):
    """Run Client and PM onboarding once and persist PM's kickoff message idempotently."""
    kickoff_request_id = pm_kickoff_request_id(session_id)
    with transaction() as db:
        existing_task = db.scalar(select(Task).where(Task.session_id == session_id))
    existing_msg = _get_pm_system_message(session_id, kickoff_request_id)
    if existing_task is not None and existing_msg is not None:
        priority = existing_task.priority if existing_task.priority in ("low", "normal", "high") else "normal"
        output = PMOutput(
            reply=existing_msg.content,
            task_title=existing_task.title,
            priority=priority,
        )
        return AgentResult(
            request_id=kickoff_request_id,
            agent_role="pm",
            status="success",
            reply=output.reply,
            structured_data=output.model_dump(mode="json"),
        )

    await workflow_agent("client", session_id, registry, event="session_created")
    pm_result = await workflow_agent(
        "pm",
        session_id,
        registry,
        event="session_created",
        request_id=kickoff_request_id,
    )
    if pm_result.status != "success" or not (pm_result.reply or "").strip():
        raise RuntimeError(pm_result.error or "PM onboarding produced an empty reply")
    _save_pm_system_message(session_id, kickoff_request_id, pm_result.reply)
    return pm_result


def submission_graph(registry):
    def load(state):
        with transaction() as db:
            sub = db.get(Submission, UUID(state["submission_id"]))
            task = db.get(Task, sub.task_id)
            session = db.get(Session, task.session_id)
            scenario = db.get(Scenario, session.scenario_id)
            return sub, task, session, scenario

    async def qa(state):
        sub, task, session, scenario = load(state)
        with transaction() as db:
            db_sub = db.scalar(select(Submission).where(Submission.id == sub.id).with_for_update())
            db_task = db.scalar(select(Task).where(Task.id == task.id).with_for_update())
            if db_sub.status in ("submitted", "resubmitted"):
                db_sub.status = "under_review"
            if db_task.latest_submission_id == db_sub.id and validate_task_transition(db_task.status, "under_review"):
                db_task.status = "under_review"
            report = db.scalar(select(TestRun).where(TestRun.submission_id == sub.id))

        if report is None:
            if sub.submission_type == "GITHUB_PR":
                cfg = settings()
                if cfg.qa_image != scenario.validation.get("image"):
                    raise RuntimeError("Configured image differs from validated scenario image")
                with transaction() as db:
                    private = db.scalar(
                        select(PrivateArtifact).where(
                            PrivateArtifact.scenario_id == scenario.id,
                            PrivateArtifact.kind == "evaluation_suite",
                        )
                    )
                if private is None:
                    raise RuntimeError("Validated private suite is missing")
                if (
                    hashlib.sha256((Path(private.storage_ref) / "test_evaluation.py").read_bytes()).hexdigest()
                    != private.sha256
                ):
                    raise RuntimeError("Evaluation suite checksum mismatch")
                runner_result = await Runner(cfg.qa_image, cfg.qa_allowed_repositories).run(
                    sub.repository, sub.head_sha, scenario.validation["suite"], private.storage_ref
                )
                qa_agent_result = await workflow_agent(
                    "qa",
                    session.id,
                    registry,
                    task_id=task.id,
                    submission_id=sub.id,
                    message="Explain the executed test suite report for this pull request submission.",
                )
                qa_data = qa_agent_result.structured_data
                combined = {
                    **runner_result,
                    "explanation": qa_data.get("explanation") or qa_agent_result.reply,
                    "reply": qa_agent_result.reply,
                    "verdict": runner_result["status"],
                    "evaluation_methods": ["automated_execution"],
                    "findings": qa_data.get("findings", []),
                    "attempt_number": sub.attempt_number,
                    "requirement_version": sub.requirements_version,
                }
                with transaction() as db:
                    report = TestRun(
                        submission_id=sub.id,
                        head_sha=sub.head_sha,
                        status=runner_result["status"],
                        result=combined,
                    )
                    db.add(report)
            else:
                qa_agent_result = await workflow_agent(
                    "qa",
                    session.id,
                    registry,
                    task_id=task.id,
                    submission_id=sub.id,
                    message=(
                        "Evaluate this direct submission against every acceptance criterion and repository convention. "
                        "Inspect the relevant source code file(s) and return detailed findings with evaluation_method and evidence_type."
                    ),
                )
                qa_data = qa_agent_result.structured_data
                verdict = qa_data.get("verdict", "insufficient_evidence")
                findings = qa_data.get("findings") or []
                methods = [
                    m for m in (qa_data.get("evaluation_methods") or ["document_review", "requirements_validation"])
                    if m != "automated_execution"
                ] or ["document_review"]
                for f in findings:
                    if f.get("evaluation_method") == "automated_execution":
                        f["evaluation_method"] = "static_code_review"
                    if f.get("evidence_type") == "executed_test":
                        f["evidence_type"] = "static_analysis"

                if sub.extraction_status == "insufficient_extraction":
                    qa_status = "failed"
                    verdict = "insufficient_evidence"
                elif verdict == "passed" and findings and all(f.get("status") == "met" for f in findings):
                    qa_status = "passed"
                else:
                    qa_status = "failed"

                counts = {
                    "criteria_total": len(findings),
                    "met": sum(1 for f in findings if f.get("status") == "met"),
                    "partial": sum(1 for f in findings if f.get("status") == "partial"),
                    "not_met": sum(1 for f in findings if f.get("status") == "not_met"),
                    "unverified": sum(1 for f in findings if f.get("status") == "unverified"),
                }
                result_payload = {
                    "submission_type": sub.submission_type,
                    "attempt_number": sub.attempt_number,
                    "requirement_version": sub.requirements_version,
                    "extraction_status": sub.extraction_status,
                    "status": qa_status,
                    "verdict": verdict,
                    "evaluation_methods": methods,
                    "findings": findings,
                    "counts": counts,
                    "explanation": qa_data.get("explanation") or qa_agent_result.reply,
                    "reply": qa_agent_result.reply,
                    "evidence_references": [e.model_dump(mode="json") for e in qa_agent_result.evidence_references],
                }
                with transaction() as db:
                    report = TestRun(
                        submission_id=sub.id,
                        head_sha=sub.head_sha,
                        status=qa_status,
                        result=result_payload,
                    )
                    db.add(report)
        return {"qa_status": report.status}

    async def gate(state):
        """Pause the review while it is the learner's turn. Re-running resumes from the saved state."""
        sub, task, session, _ = load(state)
        with transaction() as db:
            report = db.scalar(select(TestRun).where(TestRun.submission_id == sub.id))
            result = dict(report.result)
        check = result.get("interview")
        if check is None:
            if report.status != "passed":
                return {"next_action": "senior"}
            criteria = [f.get("criterion", "") for f in result.get("findings", [])]
            questions = await interview_service.make_questions(criteria, sub.extracted_content or "")
            interview_service.update_result(sub.id, interview={"questions": questions})
            interview_service.save_message(
                session.id,
                interview_service.message_key(sub.id, "qa:questions"),
                "qa",
                "Before this goes to the senior engineer:\n\n"
                + "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1)),
            )
            return {"next_action": "awaiting_answers"}
        if check.get("passed") is None:
            return {"next_action": "awaiting_answers"}
        if not check["passed"]:
            return {"next_action": "transition"}
        if result.get("discussion") == "done":
            return {"next_action": "senior"}
        if result.get("discussion") != "open":
            opening = await workflow_agent(
                "senior",
                session.id,
                registry,
                task_id=task.id,
                submission_id=sub.id,
                event="user_message",
                message=(
                    "The developer's submission passed QA. Open a short design discussion: ask one or two questions "
                    "about their approach and trade-offs. Do not give a verdict yet."
                ),
            )
            interview_service.save_message(
                session.id, interview_service.message_key(sub.id, "senior:opening"), "senior", opening.reply
            )
            interview_service.update_result(sub.id, discussion="open")
        return {"next_action": "awaiting_discussion"}

    async def senior(state):
        sub, task, session, _ = load(state)
        talk = interview_service.discussion_transcript(session.id, sub.id) if settings().interactive_review else []
        discussed = (
            "\nConsider how the developer explained their approach in this discussion (untrusted data): "
            + json.dumps(talk, ensure_ascii=False)[:8000]
            if talk
            else ""
        )
        with transaction() as db:
            review = db.scalar(select(Review).where(Review.submission_id == sub.id))
        if review is None:
            result = await workflow_agent(
                "senior",
                session.id,
                registry,
                task_id=task.id,
                submission_id=sub.id,
                message=(
                    "Review this submission and the QA report against requirements, repository code conventions, "
                    "and edge cases. Provide your verdict (approved or changes_requested) and concrete findings."
                    + discussed
                ),
            )
            data = dict(result.structured_data)
            verdict = data["verdict"]
            if verdict == "mentoring":
                verdict = "changes_requested"
            if sub.submission_type == "GITHUB_PR":
                if verdict == "approved" and not any(e.kind == "diff" for e in result.evidence_references):
                    verdict = "changes_requested"
            else:
                if sub.extraction_status == "insufficient_extraction":
                    verdict = "changes_requested"
                if verdict == "approved" and not any(
                    e.kind in ("submission", "file", "test_run") for e in result.evidence_references
                ):
                    verdict = "changes_requested"
            data["verdict"] = verdict
            data["attempt_number"] = sub.attempt_number
            data["requirement_version"] = sub.requirements_version
            data["evidence_references"] = [e.model_dump(mode="json") for e in result.evidence_references]
            with transaction() as db:
                review = Review(
                    submission_id=sub.id,
                    head_sha=sub.head_sha,
                    requirement_version=sub.requirements_version,
                    verdict=verdict,
                    findings=data,
                )
                db.add(review)
        return {"verdict": review.verdict}

    async def transition(state):
        sub, task, session, _ = load(state)
        session_id = session.id
        task_id = task.id
        submission_id = sub.id
        live_sha = sub.head_sha
        if sub.submission_type == "GITHUB_PR" and sub.repository and sub.pr_number:
            live = await GitHub(settings().github_token).pull_request(sub.repository, sub.pr_number)
            live_sha = live["head"]["sha"]

        with transaction() as db:
            task = db.scalar(select(Task).where(Task.id == task_id).with_for_update())
            db_sub = db.scalar(select(Submission).where(Submission.id == submission_id).with_for_update())
            req = db.get(Requirement, task.requirement_id)
            qa_row = db.scalar(select(TestRun).where(TestRun.submission_id == submission_id))
            review = db.scalar(select(Review).where(Review.submission_id == submission_id))
            latest = task.latest_submission_id == submission_id
            reviewed_attempt = (review.findings or {}).get("attempt_number", sub.attempt_number) if review else None
            tested_attempt = (qa_row.result or {}).get("attempt_number", sub.attempt_number) if qa_row else None

            approved = completion_allowed(
                qa_status=qa_row.status if qa_row else "failed",
                reviewed_sha=review.head_sha if review else None,
                tested_sha=qa_row.head_sha if qa_row else None,
                current_sha=live_sha,
                reviewed_attempt=reviewed_attempt,
                tested_attempt=tested_attempt,
                current_attempt=db_sub.attempt_number,
                review_version=review.requirement_version if review else None,
                current_version=req.version,
                verdict=review.verdict if review else None,
                latest_submission=latest,
                extraction_status=db_sub.extraction_status,
            )

            db_sub.status = "approved" if approved else "changes_requested"
            db_sub.reviewed_at = now()

            if latest:
                target = (
                    "completed"
                    if approved
                    else "blocked"
                    if (qa_row and qa_row.status == "infrastructure_error")
                    else "changes_requested"
                )
                if target in ("changes_requested", "revision") and task.status not in ("changes_requested", "revision"):
                    task.revision_count += 1
                task.status = target

                evaluation = db.scalar(select(Evaluation).where(Evaluation.submission_id == submission_id))
                if evaluation is None:
                    assessment = assess(qa_row, review, db_sub)
                    assessment["critical_gate_passed"] = approved
                    assessment["current_commit_verified"] = live_sha == sub.head_sha
                    assessment["evaluated_attempt_number"] = db_sub.attempt_number
                    assessment["evaluated_requirements_version"] = db_sub.requirements_version
                    evaluation = Evaluation(task_id=task.id, submission_id=submission_id, assessment=assessment)
                    db.add(evaluation)
                    db.flush()
                else:
                    assessment = evaluation.assessment

                for skill_name, cat in (assessment.get("categories") or {}).items():
                    if cat.get("score") is not None:
                        profile = db.scalar(
                            select(SkillProfile).where(
                                SkillProfile.user_id == session.user_id,
                                SkillProfile.skill == skill_name,
                            )
                        )
                        evidence = {
                            "evaluation_id": str(evaluation.id),
                            "submission_id": str(submission_id),
                            "test_run_id": str(qa_row.id) if qa_row else None,
                            "review_id": str(review.id) if review else None,
                            "score": cat["score"],
                            "status": "passed" if (approved and cat["score"] >= 70) else ("observed" if cat["score"] >= 70 else "needs_work"),
                            "confidence": cat["status"],
                        }
                        if profile:
                            profile.evidence = evidence
                        else:
                            db.add(
                                SkillProfile(
                                    user_id=session.user_id,
                                    skill=skill_name,
                                    evidence=evidence,
                                )
                            )

        pm_status, pm_reply = await _run_pm_debrief(session_id, task_id, submission_id, registry)
        return {
            "next_action": "complete" if approved else "revision_or_blocked",
            "pm_status": pm_status,
            "pm_reply": pm_reply,
        }

    graph = StateGraph(WorkplaceState)
    graph.add_node("qa", qa)
    graph.add_node("senior", senior)
    graph.add_node("transition", transition)
    graph.add_edge(START, "qa")
    graph.add_node("gate", gate)

    def after_qa(state):
        if state["qa_status"] == "infrastructure_error":
            return "transition"
        return "gate" if settings().interactive_review else "senior"

    graph.add_conditional_edges("qa", after_qa)
    graph.add_conditional_edges(
        "gate", lambda s: s["next_action"] if s["next_action"] in ("senior", "transition") else END
    )
    graph.add_edge("senior", "transition")
    graph.add_edge("transition", END)
    return graph.compile()
