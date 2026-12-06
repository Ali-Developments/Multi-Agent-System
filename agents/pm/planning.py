"""Deterministic context analysis, priority reasoning signals, and review-gate state for PM."""

import re
from typing import Any, Literal

from agents.pm.schemas import (
    BlockerType,
    OperatingMode,
    PMFrame,
    Priority,
    RecommendedCoworker,
    ReviewOutcome,
)
from agents.pm.validation import qa_pass_has_evidence
from core.contracts import AgentRequest
from core.policies import completion_allowed

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
VAGUE_TERMS_RE = re.compile(r"\b(etc\.?|tbd|to be determined|various|appropriate|as needed|somehow)\b", re.IGNORECASE)

HIGH_RISK_TERMS_RE = re.compile(
    r"\b(security|vulnerab\w+|auth(?:entication|orization)?|data loss|corrupt\w+|crash\w*|zerodivision\w*|"
    r"blocking|blocker|urgent|critical|production|outage|race condition|deadlock)\b",
    re.IGNORECASE,
)
LOW_RISK_TERMS_RE = re.compile(r"\b(typo|formatting|cosmetic|docs|documentation|readme|cleanup)\b", re.IGNORECASE)

UNCLEAR_REQ_CUES_RE = re.compile(
    r"\b(unclear|ambiguous|contradict\w*|what should happen|expected behavior|business rule|"
    r"requirement|scope|client|edge case mean)\b|المتطلب|مش واضح|تعارض|العميل",
    re.IGNORECASE,
)
TECHNICAL_CUES_RE = re.compile(
    r"\b(how do i|how to implement|architecture|closure|refactor|convention|repository|which file|"
    r"tinydb|syntax|exception|design pattern|stuck on code|don'?t know how to code)\b|الكود|أعملها إزاي|ازاي اكتب",
    re.IGNORECASE,
)
TESTING_CUES_RE = re.compile(
    r"\b(unit test|pytest|test case|test strategy|coverage|how to test|qa finding|reproduce)\b|اختبار|تيست",
    re.IGNORECASE,
)


def language_for(channel: str, message: str) -> Literal["en", "ar"]:
    if channel == "voice":
        return "ar"
    return "ar" if ARABIC_RE.search(message or "") else "en"


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    out: list[str] = []
    for item in value:
        if isinstance(item, dict):
            text = str(item.get("text") or item.get("description") or "").strip()
        else:
            text = str(item).strip()
        if text:
            out.append(text)
    return out


def _operating_mode(event_type: str) -> OperatingMode:
    if event_type == "session_created":
        return "onboarding_planning"
    if event_type == "submission_review":
        return "review_synthesis"
    return "progress_consultation"


def _select_active_task(
    raw_tasks: list[dict[str, Any]],
    requested_task_id: Any,
) -> dict[str, Any] | None:
    """Select the active task deterministically without falling back to unrelated tasks."""
    if not raw_tasks:
        return None
    if requested_task_id is not None:
        target = str(requested_task_id)
        return next(
            (t for t in raw_tasks if t.get("id") is not None and str(t.get("id")) == target),
            None,
        )
    return next(
        (t for t in reversed(raw_tasks) if str(t.get("status") or "").lower() != "completed"),
        raw_tasks[-1],
    )


def _indexed_requirement_items(
    texts: list[str],
    prefix: str,
    requirement_id: str | None,
    version: int | None,
) -> list[dict[str, Any]]:
    return [
        {"ref": f"{prefix}{i}", "text": text, "requirement_id": requirement_id, "version": version}
        for i, text in enumerate(texts, start=1)
    ]


def _analyze_requirements(
    requirement_rows: list[dict[str, Any]],
    scenario: dict[str, Any],
) -> dict[str, Any]:
    rows = sorted(requirement_rows or [], key=lambda r: r.get("version", 0))
    if not rows:
        return {
            "has_row": False,
            "latest_id": None,
            "latest_version": None,
            "req_items": [],
            "ac_items": [],
            "previous_versions": [],
            "version_changes": [],
            "missing": True,
            "ambiguities": ["No approved business requirements exist yet for this session."],
        }

    latest = rows[-1]
    latest_id = str(latest["id"])
    latest_ver = latest.get("version")
    content = latest.get("content") or {}
    req_texts = _as_list(content.get("requirements"))
    ac_texts = _as_list(content.get("acceptance_criteria"))

    # Fall back to scenario public_context only if the Requirement row is populated via standard flow
    # (never fabricate requirements if both row arrays are empty).
    req_items = _indexed_requirement_items(req_texts, "R", latest_id, latest_ver)
    ac_items = _indexed_requirement_items(ac_texts, "AC", latest_id, latest_ver)

    version_changes: list[str] = []
    if len(rows) > 1:
        prev = rows[-2]
        prev_content = prev.get("content") or {}
        prev_reqs = set(_as_list(prev_content.get("requirements")))
        curr_reqs = set(req_texts)
        prev_acs = set(_as_list(prev_content.get("acceptance_criteria")))
        curr_acs = set(ac_texts)
        for added in sorted(curr_reqs - prev_reqs):
            version_changes.append(f"Added requirement in v{latest_ver}: {added}")
        for removed in sorted(prev_reqs - curr_reqs):
            version_changes.append(f"Removed/replaced requirement from v{prev.get('version')}: {removed}")
        for added in sorted(curr_acs - prev_acs):
            version_changes.append(f"Added acceptance criterion in v{latest_ver}: {added}")
        for removed in sorted(prev_acs - curr_acs):
            version_changes.append(f"Removed/replaced acceptance criterion from v{prev.get('version')}: {removed}")

    ambiguities: list[str] = []
    missing = not req_items and not ac_items
    if missing:
        ambiguities.append("Requirement record exists but contains no client requirements or acceptance criteria.")
    elif not ac_items:
        ambiguities.append("No public acceptance criteria are defined; verify completion expectations with Client Agent.")
    elif not req_items:
        ambiguities.append("Business requirements list is empty; confirm underlying business objective with Client Agent.")

    for item in req_items + ac_items:
        text = item["text"]
        if len(text.split()) < 4 or VAGUE_TERMS_RE.search(text):
            ambiguities.append(
                f"{item['ref']} ('{text}') may leave edge cases underspecified; clarify details with Client Agent if needed."
            )

    if not scenario.get("business_context"):
        ambiguities.append("Scenario business context is missing; confirm stakeholder goal with Client Agent.")

    return {
        "has_row": True,
        "latest_id": latest_id,
        "latest_version": latest_ver,
        "req_items": req_items,
        "ac_items": ac_items,
        "previous_versions": [{"id": str(r["id"]), "version": r.get("version")} for r in rows[:-1]],
        "version_changes": version_changes,
        "missing": missing,
        "ambiguities": ambiguities,
    }


def _priority_signals(
    scenario: dict[str, Any],
    company_policies: dict[str, Any],
    req_items: list[dict[str, Any]],
    ac_items: list[dict[str, Any]],
    active_task: dict[str, Any] | None,
    qa_report: dict[str, Any] | None,
    senior_review: dict[str, Any] | None,
) -> tuple[Priority, list[str]]:
    signals: list[str] = []
    explicit_priority = str(scenario.get("priority") or "").lower()
    if explicit_priority in ("low", "normal", "high"):
        signals.append(f"Approved scenario/client priority is '{explicit_priority}'.")
        return explicit_priority, signals  # type: ignore[return-value]

    category = str(scenario.get("task_category") or "").lower()
    difficulty = str(scenario.get("difficulty") or "").lower()
    combined_text = " ".join(
        [
            str(scenario.get("business_context") or ""),
            str(scenario.get("task_title") or ""),
            *(i["text"] for i in req_items),
            *(i["text"] for i in ac_items),
        ]
    )

    score = 0
    if category in ("bugfix", "hotfix", "security", "incident"):
        score += 2
        signals.append(f"Task category '{category}' addresses defect/risk resolution.")
    elif category in ("docs", "chore", "cleanup"):
        score -= 1
        signals.append(f"Task category '{category}' is non-blocking maintenance.")

    if HIGH_RISK_TERMS_RE.search(combined_text):
        score += 1
        signals.append("Requirements include safety, crash, data integrity, or blocking risk terms.")
    elif LOW_RISK_TERMS_RE.search(combined_text) and not HIGH_RISK_TERMS_RE.search(combined_text):
        score -= 1
        signals.append("Scope appears low-risk / cosmetic.")

    if scenario.get("prerequisites"):
        signals.append(f"Has {len(scenario['prerequisites'])} prerequisite skill/task dependencies.")

    if active_task and (active_task.get("revision_count") or 0) >= 2:
        score += 1
        signals.append(f"Task has {active_task.get('revision_count')} prior revisions requiring resolution.")

    if isinstance(qa_report, dict) and qa_report.get("status") == "failed":
        counts = qa_report.get("counts") or {}
        if isinstance(counts, dict) and (counts.get("not_met") or 0) > 0:
            signals.append(f"QA reported {counts.get('not_met')} unmet acceptance criterion/criteria.")
    if isinstance(senior_review, dict) and senior_review.get("verdict") == "changes_requested":
        signals.append("Senior Engineer requested technical revisions before approval.")

    if company_policies.get("default_priority") in ("low", "normal", "high") and score == 0:
        default_p = company_policies["default_priority"]
        signals.append(f"Company policy default priority is '{default_p}'.")
        return default_p, signals

    if score >= 2:
        return "high", signals
    if score <= -1:
        return "low", signals
    if not signals:
        signals.append(
            f"Standard bounded {difficulty or 'engineering'} deliverable without urgent incident flags; normal priority fits."
        )
    return "normal", signals


def _classify_review_state(
    event_type: str,
    active_task: dict[str, Any] | None,
    submission: dict[str, Any] | None,
    qa_report: dict[str, Any] | None,
    senior_review: dict[str, Any] | None,
    latest_req_version: int | None,
) -> tuple[ReviewOutcome, bool, bool, bool, list[int]]:
    task_status = str(active_task.get("status") or "").lower() if active_task else ""

    unverified_pages: list[int] = []
    if submission:
        pages = (submission.get("extraction_metadata") or {}).get("pages") or []
        unverified_pages = [
            int(p["page_number"])
            for p in pages
            if p.get("status") == "image_only_unverified" and p.get("page_number") is not None
        ]

    if submission is None:
        if task_status == "blocked":
            return "task_blocked", False, False, False, []
        if event_type == "submission_review":
            return "insufficient_evidence", False, False, False, []
        if task_status in ("completed", "approved"):
            return "completed", True, False, False, []
        if task_status in ("submitted", "resubmitted", "under_review", "reviewing"):
            return "review_pending", False, False, False, []
        if task_status in ("changes_requested", "revision"):
            return "changes_requested", False, False, False, []
        return "not_applicable", False, False, False, []

    sub_id = str(submission.get("id") or submission.get("submission_id") or "")
    sub_attempt = submission.get("attempt_number")
    sub_req_ver = submission.get("requirements_version")
    extraction_status = str(submission.get("extraction_status") or "extracted")
    sub_status = str(submission.get("status") or "").lower()

    qa_dict = qa_report if isinstance(qa_report, dict) and qa_report else None
    senior_dict = senior_review if isinstance(senior_review, dict) and senior_review else None

    qa_status = str(qa_dict.get("status") or "").lower() if qa_dict else None
    qa_verdict = str(qa_dict.get("verdict") or "").lower() if qa_dict else None
    qa_attempt = qa_dict.get("attempt_number") if qa_dict else None
    qa_req_ver = qa_dict.get("requirement_version") if qa_dict else None

    review_verdict = str(senior_dict.get("verdict") or "").lower() if senior_dict else None
    review_attempt = senior_dict.get("attempt_number", sub_attempt) if senior_dict else None
    review_req_ver = senior_dict.get("requirement_version", sub_req_ver) if senior_dict else None

    latest_sub_id = str(active_task.get("latest_submission_id") or "") if active_task else ""
    is_latest = (latest_sub_id == sub_id) if (latest_sub_id and sub_id) else True

    stale = (
        (not is_latest)
        or (qa_attempt is not None and sub_attempt is not None and qa_attempt != sub_attempt)
        or (senior_dict is not None and sub_attempt is not None and review_attempt != sub_attempt)
    )
    version_mismatch = latest_req_version is not None and (
        (sub_req_ver is not None and sub_req_ver != latest_req_version)
        or (qa_req_ver is not None and qa_req_ver != latest_req_version)
        or (senior_dict is not None and review_req_ver != latest_req_version)
    )

    if qa_status == "infrastructure_error":
        return "infrastructure_failure", False, stale, version_mismatch, unverified_pages
    if task_status == "blocked":
        return "task_blocked", False, stale, version_mismatch, unverified_pages
    if stale:
        return "stale_submission", False, True, version_mismatch, unverified_pages
    if version_mismatch:
        return "requirement_version_mismatch", False, False, True, unverified_pages
    if (
        extraction_status == "insufficient_extraction"
        or qa_verdict == "insufficient_evidence"
        or (qa_status == "passed" and not qa_pass_has_evidence(qa_dict))
    ):
        return "insufficient_evidence", False, False, False, unverified_pages
    if qa_dict is None or (qa_status == "passed" and senior_dict is None):
        if sub_status in ("submitted", "resubmitted", "under_review") or task_status in (
            "submitted",
            "resubmitted",
            "under_review",
            "reviewing",
        ):
            return "review_pending", False, False, False, unverified_pages
        return "insufficient_evidence", False, False, False, unverified_pages
    if senior_dict is None and qa_status != "passed":
        return "changes_requested", False, False, False, unverified_pages

    gate_ok = completion_allowed(
        qa_status=qa_status,
        verdict=review_verdict,
        latest_submission=is_latest,
        review_version=review_req_ver,
        current_version=latest_req_version,
        reviewed_attempt=review_attempt,
        tested_attempt=qa_attempt if qa_attempt is not None else sub_attempt,
        current_attempt=sub_attempt,
        extraction_status=extraction_status,
    )
    if extraction_status == "partial_extraction":
        gate_ok = False
    if (
        task_status in ("changes_requested", "revision", "blocked", "submitted", "resubmitted", "under_review")
        and (event_type != "submission_review" or task_status in ("changes_requested", "revision", "blocked"))
    ):
        gate_ok = False

    if gate_ok:
        return "completed", True, False, False, unverified_pages
    return "changes_requested", False, False, False, unverified_pages


def _blocker_signals(
    message: str,
    outcome: ReviewOutcome,
    submission: dict[str, Any] | None,
    qa_report: dict[str, Any] | None,
    senior_review: dict[str, Any] | None,
    ambiguities: list[str],
    missing_requirements: bool,
    reports_unavailable_reason: str | None,
) -> tuple[list[str], BlockerType, RecommendedCoworker]:
    observed: list[str] = []
    blocker: BlockerType = "none"
    coworker: RecommendedCoworker = "none"

    if missing_requirements:
        observed.append("Approved requirements are missing or empty.")
        return observed, "missing_context", "client"

    if outcome == "infrastructure_failure":
        observed.append("QA execution reported an infrastructure error.")
        return observed, "infrastructure_problem", "none"
    if outcome == "task_blocked":
        observed.append("Persisted task status is 'blocked'.")
        return observed, "infrastructure_problem", "none"
    if outcome == "insufficient_evidence":
        if submission and submission.get("extraction_status") == "insufficient_extraction":
            observed.append("PDF submission extraction yielded insufficient readable text (<20 chars).")
            return observed, "extraction_issue", "none"
        if (
            isinstance(qa_report, dict)
            and str(qa_report.get("status") or "").lower() == "passed"
            and not qa_pass_has_evidence(qa_report)
        ):
            observed.append("QA report marked 'passed' without criterion findings or automated test evidence.")
            return observed, "incomplete_submission", "qa"
        observed.append("Submission lacks sufficient verifiable code/evidence for evaluation.")
        return observed, "incomplete_submission", "qa"
    if outcome == "stale_submission":
        observed.append("Review data belongs to an outdated submission attempt.")
        return observed, "incomplete_submission", "none"
    if outcome == "requirement_version_mismatch":
        observed.append("Submission or review targets an older requirement version than the latest approved version.")
        return observed, "unclear_requirement", "client"
    if outcome == "changes_requested":
        if submission and submission.get("extraction_status") == "partial_extraction":
            observed.append("Submission PDF contains image-only pages that could not be verified automatically.")
        if isinstance(qa_report, dict) and qa_report and str(qa_report.get("status") or "").lower() != "passed":
            observed.append("QA reported unmet, partial, or unverified acceptance criteria.")
        senior_dict = senior_review if isinstance(senior_review, dict) and senior_review else None
        senior_verdict = str(senior_dict.get("verdict") or "").lower() if senior_dict else ""
        if senior_verdict == "changes_requested":
            observed.append("Senior Engineer requested technical revisions before approval.")
        senior_requested_changes = bool(senior_dict and senior_verdict != "approved")
        return observed, "failed_acceptance_criteria", "senior" if senior_requested_changes else "qa"

    if reports_unavailable_reason:
        observed.append(reports_unavailable_reason)

    msg = message or ""
    if UNCLEAR_REQ_CUES_RE.search(msg):
        if ambiguities:
            observed.extend(ambiguities[:2])
        return observed, "unclear_requirement", "client"
    if TESTING_CUES_RE.search(msg):
        return observed, "testing_question", "qa"
    if TECHNICAL_CUES_RE.search(msg):
        return observed, "technical_uncertainty", "senior"

    if ambiguities and not observed:
        observed.extend(ambiguities[:2])

    return observed, blocker, coworker


def _task_requirement_context(
    active_task: dict[str, Any] | None,
    raw_reqs: list[dict[str, Any]],
) -> tuple[Priority | None, str | None, int | None, list[dict[str, Any]], list[dict[str, Any]]]:
    raw_priority = (
        str(active_task.get("priority")).strip().lower()
        if active_task and active_task.get("priority") is not None
        else ""
    )
    persisted_priority: Priority | None = (
        raw_priority if raw_priority in ("low", "normal", "high") else None  # type: ignore[assignment]
    )
    raw_req_id = active_task.get("requirement_id") if active_task else None
    persisted_requirement_id = str(raw_req_id).strip() if raw_req_id not in (None, "") else None
    req_rows_by_id = {
        str(r["id"]): r
        for r in raw_reqs
        if isinstance(r, dict) and r.get("id") is not None
    }
    linked_req_row = req_rows_by_id.get(persisted_requirement_id) if persisted_requirement_id else None
    raw_task_req_ver = linked_req_row.get("version") if linked_req_row else None
    persisted_requirement_version = (
        int(raw_task_req_ver)
        if isinstance(raw_task_req_ver, int) and not isinstance(raw_task_req_ver, bool)
        else None
    )
    linked_req_content = (linked_req_row.get("content") or {}) if linked_req_row else {}
    task_requirements = _indexed_requirement_items(
        _as_list(linked_req_content.get("requirements")),
        "R",
        persisted_requirement_id,
        persisted_requirement_version,
    )
    task_acceptance_criteria = _indexed_requirement_items(
        _as_list(linked_req_content.get("acceptance_criteria")),
        "AC",
        persisted_requirement_id,
        persisted_requirement_version,
    )
    return (
        persisted_priority,
        persisted_requirement_id,
        persisted_requirement_version,
        task_requirements,
        task_acceptance_criteria,
    )


def _merge_submission_snapshot(
    reports: dict[str, Any],
    sub_content: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if not reports.get("submission") and not sub_content:
        return None
    base = dict(reports.get("submission") or {})
    if sub_content:
        meta = sub_content.get("extraction_metadata") or {}
        base.update(
            {
                "id": base.get("id") or sub_content.get("submission_id"),
                "submission_type": sub_content.get("submission_type") or base.get("submission_type"),
                "attempt_number": sub_content.get("attempt_number", base.get("attempt_number")),
                "requirements_version": sub_content.get("requirements_version", base.get("requirements_version")),
                "extraction_status": sub_content.get("extraction_status") or base.get("extraction_status"),
                "status": sub_content.get("status") or base.get("status"),
                "extraction_metadata": meta,
                "page_count": meta.get("page_count"),
                "total_characters": meta.get("total_characters", len(sub_content.get("content") or "")),
                "has_unverified_visuals": meta.get("has_unverified_visuals", False),
            }
        )
    return base


def _trim_submission_for_prompt(merged_sub: dict[str, Any] | None) -> dict[str, Any] | None:
    if merged_sub is None:
        return None
    prompt_sub = {k: v for k, v in merged_sub.items() if k != "extraction_metadata"}
    if merged_sub.get("extraction_metadata"):
        prompt_sub["page_count"] = merged_sub["extraction_metadata"].get("page_count")
        prompt_sub["total_characters"] = merged_sub["extraction_metadata"].get("total_characters")
        prompt_sub["has_unverified_visuals"] = merged_sub["extraction_metadata"].get(
            "has_unverified_visuals", False
        )
    return prompt_sub


def build_pm_frame(request: AgentRequest, services: Any) -> tuple[PMFrame, list[dict[str, Any]]]:
    """Retrieve authorized context, history, and reports to build a deterministic PMFrame."""
    context = services.context()
    history = services.history()

    company = context.get("company") or {}
    company_policies = dict(company.get("policies") or {}) if isinstance(company, dict) else {}
    scenario = context.get("scenario") or {}
    project = context.get("project") or {}
    raw_reqs = context.get("requirements") or []
    raw_tasks = context.get("tasks") or []

    req_info = _analyze_requirements(raw_reqs, scenario)

    active_task = _select_active_task(raw_tasks, request.task_id)

    task_status = str(active_task.get("status")).lower() if active_task and active_task.get("status") else None
    (
        persisted_priority,
        persisted_requirement_id,
        persisted_requirement_version,
        task_requirements,
        task_acceptance_criteria,
    ) = _task_requirement_context(active_task, raw_reqs)
    revision_count = int(active_task.get("revision_count") or 0) if active_task else 0

    task_already_exists = request.event_type == "session_created" and len(raw_tasks) > 0

    reports: dict[str, Any] = {}
    sub_content: dict[str, Any] | None = None
    if request.event_type in ("submission_review", "user_message"):
        has_payload_sub_without_task = bool(request.payload.get("submission_id")) and request.task_id is None
        if not has_payload_sub_without_task:
            reports = services.reports() or {}
        if request.event_type == "submission_review" or (
            request.task_id is not None
            and (reports.get("submission") or (active_task and active_task.get("latest_submission_id")))
        ):
            sub_content = services.submission_content()

    merged_sub = _merge_submission_snapshot(reports, sub_content)

    reports_unavailable_reason: str | None = None
    if (
        request.event_type == "user_message"
        and active_task
        and active_task.get("latest_submission_id")
        and not reports
    ):
        reports_unavailable_reason = (
            "A submission exists for this task, but detailed QA/Senior report data was not attached "
            "because task_id was not passed on this request."
        )

    raw_qa_report = reports.get("qa")
    qa_report = raw_qa_report if isinstance(raw_qa_report, dict) else None
    raw_senior_review = reports.get("review")
    senior_review = raw_senior_review if isinstance(raw_senior_review, dict) else None
    raw_attempt_history = reports.get("attempt_history") or []
    attempt_history = [
        {
            "attempt_number": entry.get("attempt_number"),
            "submission_id": entry.get("submission_id"),
            "submission_type": entry.get("submission_type"),
            "requirements_version": entry.get("requirements_version"),
            "extraction_status": entry.get("extraction_status"),
            "status": entry.get("status"),
            "qa_status": entry.get("qa_status"),
            "senior_verdict": entry.get("senior_verdict"),
            "submitted_at": entry.get("submitted_at"),
        }
        for entry in raw_attempt_history[-10:]
        if isinstance(entry, dict)
    ]

    effective_req_version = (
        persisted_requirement_version if persisted_requirement_version is not None else req_info["latest_version"]
    )
    outcome, gate_ok, stale, version_mismatch, unverified_pages = _classify_review_state(
        request.event_type,
        active_task,
        merged_sub,
        qa_report,
        senior_review,
        effective_req_version,
    )

    suggested_priority, priority_signals = _priority_signals(
        scenario,
        company_policies,
        req_info["req_items"],
        req_info["ac_items"],
        active_task,
        qa_report,
        senior_review,
    )
    if persisted_priority is not None and (request.event_type != "session_created" or task_already_exists):
        suggested_priority = persisted_priority

    observed_blockers, suggested_blocker, suggested_coworker = _blocker_signals(
        request.message,
        outcome,
        merged_sub,
        qa_report,
        senior_review,
        req_info["ambiguities"],
        req_info["missing"],
        reports_unavailable_reason,
    )

    # Strip raw extraction_metadata.pages blob once unverified_pages is extracted to keep prompt lean
    prompt_sub = _trim_submission_for_prompt(merged_sub)

    frame = PMFrame(
        request_id=str(request.request_id),
        event_type=request.event_type,
        channel=request.channel,
        language=language_for(request.channel, request.message),
        mode=_operating_mode(request.event_type),
        company_name=company.get("name") if isinstance(company, dict) else None,
        company_policies=company_policies,
        project_repository=project.get("repository"),
        base_sha=project.get("base_sha"),
        scenario_id=str(context.get("scenario_id") or "") or None,
        ticket_key=scenario.get("ticket_key"),
        scenario_title=scenario.get("task_title"),
        business_context=scenario.get("business_context"),
        task_category=scenario.get("task_category"),
        difficulty=scenario.get("difficulty"),
        estimated_minutes=scenario.get("estimated_minutes"),
        expected_skills=_as_list(scenario.get("expected_skills")),
        learning_objectives=_as_list(scenario.get("learning_objectives")),
        prerequisites=_as_list(scenario.get("prerequisites")),
        public_test_references=_as_list(scenario.get("public_test_references")),
        mentoring_policy=scenario.get("mentoring_policy"),
        hidden_suite_name=str(scenario.get("suite") or "") or None,
        has_requirement_row=req_info["has_row"],
        latest_requirement_id=req_info["latest_id"],
        latest_requirement_version=req_info["latest_version"],
        requirements_items=req_info["req_items"],
        acceptance_criteria=req_info["ac_items"],
        previous_versions=req_info["previous_versions"],
        version_changes=req_info["version_changes"],
        missing_requirements=req_info["missing"],
        potential_ambiguities=req_info["ambiguities"],
        existing_tasks=list(raw_tasks),
        active_task=active_task,
        task_already_exists_for_onboarding=task_already_exists,
        task_status=task_status,
        persisted_priority=persisted_priority,
        persisted_requirement_id=persisted_requirement_id,
        persisted_requirement_version=persisted_requirement_version,
        task_requirements=task_requirements,
        task_acceptance_criteria=task_acceptance_criteria,
        revision_count=revision_count,
        submission=prompt_sub,
        reports_unavailable_reason=reports_unavailable_reason,
        qa_report=qa_report,
        senior_review=senior_review,
        attempt_history=attempt_history,
        completion_gate_passed=gate_ok,
        stale_submission=stale,
        requirement_version_mismatch=version_mismatch,
        unverified_pages=unverified_pages,
        review_outcome=outcome,
        suggested_priority=suggested_priority,
        priority_signals=priority_signals,
        observed_blockers=observed_blockers,
        suggested_blocker=suggested_blocker,
        suggested_coworker=suggested_coworker,
        allowed_evidence=list(getattr(services, "evidence", []) or []),
    )
    return frame, history
