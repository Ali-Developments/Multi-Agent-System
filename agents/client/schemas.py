"""Client-internal decision schema.

This schema is private to ``agents/client``. The LLM fills it in one call; deterministic
code then validates it and maps it onto the shared, unchanged ``ClientOutput`` contract
(``reply``, ``evidence``, ``requirement_ids``, ``clarification``) plus an optional
``ProposedEvent(type="clarification")``. Nothing here is a shared public contract.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal[
    "kickoff",  # session_created business briefing
    "requirement_explanation",  # "what do you need / why does it matter"
    "clarification",  # "what should happen when ..."
    "solution_feedback",  # developer describes intended behaviour of their solution
    "implementation_request",  # developer asks the client to write / give the code
    "change_request",  # developer (or client) wants to add / modify / drop scope
    "out_of_scope",  # unrelated to this project, or asks for things the client cannot know
    "other",  # greetings, thanks, small talk
]

AnswerStatus = Literal[
    "confirmed",  # directly stated by an approved requirement / acceptance criterion
    "interpretation",  # reasonable business reading, NOT approved
    "unknown",  # the approved material does not decide this
    "not_applicable",  # greetings, refusals, kickoff overview
]

ChangeType = Literal[
    "new_business_constraint",
    "modified_acceptance_criterion",
    "reported_production_bug",
    "behavior_change",
    "priority_change",
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChangeProposal(Strict):
    target_ref: str = Field(
        description='Catalog reference of the requirement being changed (e.g. "R2", "AC1") or "NEW".'
    )
    change_type: ChangeType
    proposed_change: str = Field(min_length=1, max_length=1200)
    business_justification: str = Field(min_length=1, max_length=1200)
    priority: Literal["low", "normal", "high"] = "normal"
    impact: str = Field(min_length=1, max_length=1200)
    existing_work_may_need_revision: bool = False


class ClientDecision(Strict):
    intent: Intent
    answer_status: AnswerStatus
    requirement_refs: list[str] = Field(
        default_factory=list, description='Catalog references used, e.g. ["R1", "AC2"].'
    )
    reply: str = Field(min_length=1, max_length=6000)
    clarified_expectation: str | None = Field(default=None, max_length=1200)
    open_question: str | None = Field(default=None, max_length=800)
    change_proposal: ChangeProposal | None = None
