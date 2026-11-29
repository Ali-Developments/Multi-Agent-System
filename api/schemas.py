from uuid import UUID, uuid4
from typing import Literal
from pydantic import Field
from core.contracts import Contract


class ChatInput(Contract):
    request_id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    conversation_id: UUID
    task_id: UUID | None = None
    message: str = Field(min_length=1, max_length=16000)
    channel: Literal["text", "voice"] = "text"


class SessionInput(Contract):
    scenario_id: UUID
    working_repository: str | None = None


class TextSubmissionInput(Contract):
    text_content: str = Field(min_length=1, max_length=200000)


class SubmissionInput(Contract):
    pr_number: int = Field(ge=1)


class DeliveryInput(Contract):
    status: Literal["interrupted", "playout_observed"]


class VoiceInput(Contract):
    session_id: UUID
