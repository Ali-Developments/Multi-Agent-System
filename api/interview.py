"""The learner's side of the review: answer QA's questions, then finish the senior discussion."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select

from api.auth import authenticated_user
from core.contracts import Contract
from database.connection import transaction
from database.models import Submission, Task, TestRun
from services import interview as service
from services.agent_services import owned_session

router = APIRouter(prefix="/submissions", tags=["interview"])


class Answers(Contract):
    answers: list[str] = Field(min_length=1, max_length=3)


def _load(submission_id: UUID, user):
    with transaction() as db:
        sub = db.get(Submission, submission_id)
        if sub is None:
            raise HTTPException(404, "Submission not found")
        task = db.get(Task, sub.task_id)
        owned_session(db, task.session_id, user.id)
        row = db.scalar(select(TestRun).where(TestRun.submission_id == submission_id))
        return sub, task, dict(row.result) if row else {}


def _state(result: dict) -> dict:
    interview = result.get("interview") or {}
    return {
        "questions": interview.get("questions", []),
        "passed": interview.get("passed"),
        "score": interview.get("score"),
        "feedback": interview.get("feedback"),
        "discussion": result.get("discussion"),
        "spoken_answers": interview.get("voice_answers", []),
    }


def _resume(db, submission_id: UUID) -> None:
    if not service.resume_review(db, submission_id):
        raise HTTPException(409, "The review is still running. Try again in a moment.")


@router.get("/{submission_id}/interview")
def get_interview(submission_id: UUID, user=Depends(authenticated_user)):
    return _state(_load(submission_id, user)[2])


@router.post("/{submission_id}/interview/answers")
async def answer(submission_id: UUID, body: Answers, user=Depends(authenticated_user)):
    sub, task, result = _load(submission_id, user)
    interview = result.get("interview")
    if not interview or interview.get("passed") is not None or task.latest_submission_id != sub.id:
        raise HTTPException(409, "There are no open questions for this submission.")
    questions = interview["questions"]
    answers = [a.strip()[:4000] for a in body.answers]
    if len(answers) != len(questions) or not all(answers):
        raise HTTPException(400, "Answer every question.")

    grade = await service.submit_answers(task.session_id, sub.id, answers)
    if grade is None:
        raise HTTPException(409, "The review is still running, or these questions were already answered.")
    return {"passed": grade.score >= service.PASS_SCORE, "score": grade.score, "feedback": grade.feedback}


@router.post("/{submission_id}/discussion/finish")
def finish_discussion(submission_id: UUID, user=Depends(authenticated_user)):
    sub, task, result = _load(submission_id, user)
    if result.get("discussion") != "open" or task.latest_submission_id != sub.id:
        raise HTTPException(409, "There is no open discussion for this submission.")
    if not any(line["from"] == "developer" for line in service.discussion_transcript(task.session_id, sub.id)):
        raise HTTPException(409, "Tell the senior engineer about your approach first.")
    with transaction() as db:
        row = db.scalar(select(TestRun).where(TestRun.submission_id == sub.id).with_for_update())
        row.result = {**row.result, "discussion": "done"}
        _resume(db, sub.id)
    return {"discussion": "done"}
