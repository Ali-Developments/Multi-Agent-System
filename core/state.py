from typing import TypedDict


class WorkplaceState(TypedDict, total=False):
    request_id: str
    session_id: str
    task_id: str
    submission_id: str
    active_agent: str
    qa_status: str
    verdict: str
    next_action: str
    pm_status: str
    pm_reply: str | None
