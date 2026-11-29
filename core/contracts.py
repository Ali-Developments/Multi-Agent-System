from typing import Literal, Protocol, AsyncIterator, TYPE_CHECKING
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

if TYPE_CHECKING:
    from services.agent_services import AgentServices

Role = Literal["client", "pm", "senior", "qa"]

EvaluationMethod = Literal[
    "document_review",
    "requirements_validation",
    "static_code_review",
    "test_plan_review",
    "automated_execution",
]

EvidenceType = Literal[
    "executed_test",
    "static_analysis",
    "document_evidence",
    "llm_assessment",
    "user_reported",
    "insufficient_evidence",
    "not_verified",
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AgentRequest(Contract):
    contract_version: Literal["1.0"] = "1.0"
    request_id: UUID
    session_id: UUID
    user_id: UUID
    target_agent: Role
    project_id: UUID
    task_id: UUID | None = None
    scenario_id: UUID | None = None
    conversation_id: UUID
    channel: Literal["text", "voice", "system"]
    event_type: Literal["user_message", "session_created", "submission_review"] = "user_message"
    message: str = Field(max_length=16000)
    payload: dict = Field(default_factory=dict)
    correlation_id: UUID


class Evidence(Contract):
    kind: Literal["scenario", "requirement", "file", "diff", "submission", "test_run", "review"]
    reference: str
    commit_sha: str | None = None


class QAFinding(Contract):
    criterion: str
    status: Literal["met", "not_met", "partial", "unverified"] = "unverified"
    evaluation_method: EvaluationMethod = "document_review"
    evidence_type: EvidenceType = "document_evidence"
    detail: str


class RoleOutput(Contract):
    reply: str = Field(min_length=1, max_length=24000)
    evidence: list[Evidence] = Field(default_factory=list)


class ClientOutput(RoleOutput):
    requirement_ids: list[str] = Field(default_factory=list)
    clarification: str | None = None


class PMOutput(RoleOutput):
    task_title: str | None = None
    priority: Literal["low", "normal", "high"] = "normal"


class SeniorOutput(RoleOutput):
    verdict: Literal["mentoring", "approved", "changes_requested"] = "mentoring"
    findings: list[str] = Field(default_factory=list)


class QAOutput(RoleOutput):
    explanation: str
    verdict: Literal["passed", "failed", "changes_requested", "insufficient_evidence"] = "insufficient_evidence"
    evaluation_methods: list[EvaluationMethod] = Field(default_factory=lambda: ["document_review"])
    findings: list[QAFinding] = Field(default_factory=list)


OUTPUTS = {"client": ClientOutput, "pm": PMOutput, "senior": SeniorOutput, "qa": QAOutput}


class ProposedEvent(Contract):
    type: Literal["clarification", "task_proposed", "review_proposed"]
    data: dict


class AgentResult(Contract):
    request_id: UUID
    agent_role: Role
    status: Literal["success", "error"]
    reply: str
    structured_data: dict = Field(default_factory=dict)
    proposed_events: list[ProposedEvent] = Field(default_factory=list)
    evidence_references: list[Evidence] = Field(default_factory=list)
    error: str | None = None

    @model_validator(mode="after")
    def validate_output(self):
        if self.status == "success":
            output = OUTPUTS[self.agent_role].model_validate(self.structured_data)
            if output.reply != self.reply:
                raise ValueError("Public reply must equal structured reply")
        elif not self.error:
            raise ValueError("Errors require a safe error code")
        return self


class AgentStreamEvent(Contract):
    type: Literal["text_delta", "final", "error", "status"]
    text: str = ""
    result: AgentResult | None = None
    error: str | None = None

    @model_validator(mode="after")
    def terminal(self):
        if self.type == "final" and (self.result is None or self.result.status != "success"):
            raise ValueError("Final event requires a successful result")
        if self.type == "error" and not self.error:
            raise ValueError("Error event requires error code")
        return self


class AgentInterface(Protocol):
    async def run(self, request: AgentRequest, services: "AgentServices") -> AgentResult: ...
    def stream(self, request: AgentRequest, services: "AgentServices") -> AsyncIterator[AgentStreamEvent]: ...
