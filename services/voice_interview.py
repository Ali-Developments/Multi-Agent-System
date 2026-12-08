"""The review over a voice call: what an agent says when a call starts, and QA's spoken interview.

QA asks one question at a time and each spoken turn is one answer. When all are answered they are graded
exactly like typed answers.
"""
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel
from sqlalchemy import select

from database.connection import transaction
from database.models import Message, Task, TestRun
from services import interview as service

CALL_STARTED = "[call-started]"
NAMES = {"client": "العميل", "pm": "مدير المشروع", "senior": "المهندس السينيور", "qa": "الكيو إيه"}


class Spoken(BaseModel):
    lines: list[str]


class Turn(BaseModel):
    kind: Literal["answer", "talk"]
    reply: str


async def _understand(question: str, said: str) -> Turn:
    return await service._ask_llm(
        Turn,
        "You are a friendly QA engineer interviewing a junior developer by voice in Egyptian Arabic. The text is "
        "speech-to-text and may be imperfect. kind is 'answer' only if they tried to answer the current question, "
        "or clearly gave up or asked to move on. Asking to repeat, to explain, to wait, small talk or noise is "
        "'talk'. reply is what you say next, in short natural spoken Egyptian Arabic without symbols or Markdown. "
        "For 'talk': respond to what they said, repeating or rephrasing the question more simply, and never give "
        "or hint at the answer. For 'answer': one short neutral acknowledgement, without judging it and without "
        "asking anything.",
        {"current_question": question, "developer_said": said},
    )


async def _spoken(lines: list[str]) -> list[str]:
    """Written English (often with code) into sentences the Egyptian voice can say."""
    result = await service._ask_llm(
        Spoken,
        "Rewrite each line as natural spoken Egyptian Arabic for a text-to-speech voice. Keep the meaning and the "
        "number of lines. Keep technical names in English, and say code in words instead of symbols. No Markdown.",
        {"lines": lines},
    )
    return result.lines if len(result.lines) == len(lines) else lines


def _review(session_id: UUID):
    """(submission_id, TestRun.result) of the session's latest attempt, or (None, {})."""
    with transaction() as db:
        task = db.scalar(select(Task).where(Task.session_id == session_id, Task.latest_submission_id.is_not(None)))
        if task is None:
            return None, {}
        row = db.scalar(select(TestRun).where(TestRun.submission_id == task.latest_submission_id))
        return task.latest_submission_id, dict(row.result) if row else {}


async def reply(session_id: UUID, role: str, message: str) -> str | None:
    """What to say on this turn, or None to let the role agent answer (and record) it as usual."""
    submission_id, result = _review(session_id)
    check = result.get("interview") or {}
    interviewing = role == "qa" and check.get("questions") and check.get("passed") is None
    if not interviewing and message != CALL_STARTED:
        return None
    # Everything said on the call goes into that coworker's chat, in order.
    turn = uuid4()
    if message != CALL_STARTED:
        service.save_message(session_id, turn, role, message, sender="user")
    if interviewing:
        said = await _interview_turn(session_id, submission_id, check, message)
    else:
        said = await _greeting(session_id, submission_id, result, role)
    service.save_message(session_id, turn, role, said)
    return said


async def _greeting(session_id: UUID, submission_id: UUID | None, result: dict, role: str) -> str:
    if role == "senior" and result.get("discussion") == "open":
        with transaction() as db:
            opening = db.scalar(
                select(Message.content).where(
                    Message.session_id == session_id,
                    Message.request_id == service.message_key(submission_id, "senior:opening"),
                )
            )
        if opening:
            return (await _spoken([opening]))[0]
    return f"أهلاً، معاك {NAMES[role]}. قولّي، تحب نتكلم في إيه؟"


async def _interview_turn(session_id: UUID, submission_id: UUID, check: dict, message: str) -> str:
    questions = check["questions"]
    if len(check.get("spoken", [])) != len(questions):
        check = {**check, "spoken": await _spoken(questions)}
        service.update_result(submission_id, interview=check)
    spoken = check["spoken"]
    answers = check.get("voice_answers", [])[: len(questions)]

    def ask(index: int) -> str:
        return f"السؤال رقم {index + 1}. {spoken[index]}"

    if message == CALL_STARTED:
        if len(answers) < len(questions):
            return f"أهلاً، معاك الكيو إيه. هسألك {len(questions)} أسئلة عن الكود بتاعك. {ask(len(answers))}"
    elif len(answers) < len(questions):
        turn = await _understand(questions[len(answers)], message)
        if turn.kind == "talk":
            return turn.reply
        answers = [*answers, message.strip()[:4000]]
        service.update_result(submission_id, interview={**check, "voice_answers": answers})
        if len(answers) < len(questions):
            return f"{turn.reply} {ask(len(answers))}"

    grade = await service.submit_answers(session_id, submission_id, answers, log_answers=False)
    if grade is None:
        return "المراجعة لسه شغالة. استنى ثواني وكلمني تاني."
    if grade.score >= service.PASS_SCORE:
        return f"خلصنا. نجحت، جبت {grade.score} من مية. المهندس السينيور هيكلمك دلوقتي."
    return f"خلصنا. للأسف جبت {grade.score} من مية. بص على الملاحظات في الشات، وعدّل الكود وابعته تاني."
