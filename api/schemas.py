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
    role: Literal["client", "pm", "senior", "qa"] = "senior"
    conversation_id: UUID | None = None


class VoiceRelayChatInput(Contract):
    request_id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    conversation_id: UUID
    role: Literal["client", "pm", "senior", "qa"]
    message: str = Field(min_length=1, max_length=16000)


class VoiceRelayDeliveryInput(Contract):
    session_id: UUID
    status: Literal["interrupted", "playout_observed"]



class RegisterUserInput(Contract):
    name: str = Field(min_length=1, max_length=100)
    github_login: str | None = Field(default=None, max_length=100)
    preferences: dict = Field(default_factory=dict)


class UpdateUserPreferencesInput(Contract):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    github_login: str | None = Field(default=None, max_length=100)
    preferences: dict = Field(default_factory=dict)

