VALID_TASK_TRANSITIONS = {
    "assigned": frozenset({"in_progress", "submitted", "reviewing", "under_review"}),
    "in_progress": frozenset({"submitted", "reviewing", "under_review"}),
    "submitted": frozenset({"under_review", "reviewing", "changes_requested", "revision", "approved", "completed", "blocked"}),
    "resubmitted": frozenset({"under_review", "reviewing", "changes_requested", "revision", "approved", "completed", "blocked"}),
    "under_review": frozenset({"changes_requested", "revision", "approved", "completed", "blocked"}),
    "reviewing": frozenset({"changes_requested", "revision", "approved", "completed", "blocked"}),
    "changes_requested": frozenset({"in_progress", "resubmitted", "submitted", "under_review", "reviewing"}),
    "revision": frozenset({"in_progress", "resubmitted", "submitted", "under_review", "reviewing"}),
    "approved": frozenset({"completed"}),
    "completed": frozenset(),
    "blocked": frozenset({"in_progress", "resubmitted", "submitted", "under_review", "reviewing"}),
}


def validate_task_transition(current_status: str, target_status: str) -> bool:
    current = (current_status or "").lower()
    target = (target_status or "").lower()
    if current == target:
        return True
    return target in VALID_TASK_TRANSITIONS.get(current, frozenset())


def completion_allowed(
    *,
    qa_status,
    verdict,
    latest_submission,
    review_version,
    current_version,
    reviewed_sha=None,
    tested_sha=None,
    current_sha=None,
    reviewed_attempt=None,
    tested_attempt=None,
    current_attempt=None,
    extraction_status="extracted",
):
    if not (qa_status == "passed" and verdict == "approved" and latest_submission):
        return False
    if review_version != current_version:
        return False
    if extraction_status == "insufficient_extraction":
        return False
    if reviewed_attempt is not None or tested_attempt is not None or current_attempt is not None:
        if not (reviewed_attempt == tested_attempt == current_attempt):
            return False
    if reviewed_sha is not None or tested_sha is not None or current_sha is not None:
        if not (reviewed_sha == tested_sha == current_sha):
            return False
    return True


def execution_status(exit_code: int | None, tests: int, failures: int, errors: int):
    if exit_code is None or tests <= 0 or exit_code not in (0, 1):
        return "infrastructure_error"
    return "passed" if exit_code == 0 and failures == 0 and errors == 0 else "failed"
