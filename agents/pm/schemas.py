"""Private schemas and server-owned state frames for the Project Manager Agent.

Nothing in this module alters shared public contracts in ``core/contracts.py``.
The LangGraph workflow maps ``PMFrame`` and ``PMDecision`` deterministically onto
``PMOutput`` and ``AgentResult``.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

OperatingMode = Literal[
    "onboarding_planning",
    "review_synthesis",
    "progress_consultation",
]

PMIntent = Literal[
    "task_assignment",
    "onboarding_retry",
    "missing_requirements",
    "progress_status",
    "priority_guidance",
    "blocker_triage",
    "deadline_workload",
    "review_feedback",
    "revision_guidance",
    "requirement_change",
    "unauthorized_request",
    "general_coordination",
]

ReviewOutcome = Literal[
    "not_applicable",
    "completed",
    "changes_requested",
    "task_blocked",
    "review_pending",
    "infrastructure_failure",
    "insufficient_evidence",
    "stale_submission",
    "requirement_version_mismatch",
]

BlockerType = Literal[
    "none",
    "unclear_requirement",
    "missing_context",
    "incomplete_submission",
    "extraction_issue",
    "infrastructure_problem",
    "failed_acceptance_criteria",
    "technical_uncertainty",
    "testing_question",
]

RecommendedCoworker = Literal["none", "client", "senior", "qa"]
Priority = Literal["low", "normal", "high"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PMDecision(Strict):
    """Structured reasoning decision produced by the PM LLM node."""

    intent: PMIntent
    task_title: str | None = Field(
        default=None,
        max_length=300,
        description="Bounded actionable task title only during fresh session_created onboarding; null otherwise.",
    )
    priority: Priority = "normal"
    priority_rationale: str | None = Field(default=None, max_length=600)
    blocker_type: BlockerType = "none"
    recommended_coworker: RecommendedCoworker = "none"
    suggested_milestones: list[str] = Field(default_factory=list)
    mandatory_revisions: list[str] = Field(default_factory=list)
    optional_improvements: list[str] = Field(default_factory=list)
    ambiguities_for_client: list[str] = Field(default_factory=list)
    reply: str = Field(min_length=1, max_length=8000)


class PMFrame(BaseModel):
    """Authoritative, server-collected project management state snapshot."""

    model_config = ConfigDict(extra="forbid")

    request_id: str
    event_type: Literal["user_message", "session_created", "submission_review"]
    channel: Literal["text", "voice", "system"]
    language: Literal["en", "ar"]
    mode: OperatingMode

    company_name: str | None = None
    company_policies: dict[str, Any] = Field(default_factory=dict)
    project_repository: str | None = None
    base_sha: str | None = None
    scenario_id: str | None = None
    ticket_key: str | None = None
    scenario_title: str | None = None
    business_context: str | None = None
    task_category: str | None = None
    difficulty: str | None = None
    estimated_minutes: int | None = None
    expected_skills: list[str] = Field(default_factory=list)
    learning_objectives: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    public_test_references: list[str] = Field(default_factory=list)
    mentoring_policy: str | None = None
    hidden_suite_name: str | None = None

    has_requirement_row: bool = False
    latest_requirement_id: str | None = None
    latest_requirement_version: int | None = None
    requirements_items: list[dict[str, Any]] = Field(default_factory=list)
    acceptance_criteria: list[dict[str, Any]] = Field(default_factory=list)
    previous_versions: list[dict[str, Any]] = Field(default_factory=list)
    version_changes: list[str] = Field(default_factory=list)
    missing_requirements: bool = True
    potential_ambiguities: list[str] = Field(default_factory=list)

    existing_tasks: list[dict[str, Any]] = Field(default_factory=list)
    active_task: dict[str, Any] | None = None
    task_already_exists_for_onboarding: bool = False
    task_status: str | None = None
    persisted_priority: Priority | None = None
    persisted_requirement_id: str | None = None
    persisted_requirement_version: int | None = None
    task_requirements: list[dict[str, Any]] = Field(default_factory=list)
    task_acceptance_criteria: list[dict[str, Any]] = Field(default_factory=list)
    revision_count: int = 0

    submission: dict[str, Any] | None = None
    reports_unavailable_reason: str | None = None
    qa_report: dict[str, Any] | None = None
    senior_review: dict[str, Any] | None = None
    attempt_history: list[dict[str, Any]] = Field(default_factory=list)

    completion_gate_passed: bool = False
    stale_submission: bool = False
    requirement_version_mismatch: bool = False
    unverified_pages: list[int] = Field(default_factory=list)
    review_outcome: ReviewOutcome = "not_applicable"

    suggested_priority: Priority = "normal"
    priority_signals: list[str] = Field(default_factory=list)
    observed_blockers: list[str] = Field(default_factory=list)
    suggested_blocker: BlockerType = "none"
    suggested_coworker: RecommendedCoworker = "none"

    deadlines_supported: bool = False
    reminders_supported: bool = False
    progress_metrics_supported: bool = False
    allowed_evidence: list[dict[str, Any]] = Field(default_factory=list)

    def to_prompt_dict(self) -> dict[str, Any]:
        """Return a sanitized, bounded state view for the LLM (excludes hidden suites)."""
        return {
            "operating_mode": self.mode,
            "event_type": self.event_type,
            "channel": self.channel,
            "response_language": "Egyptian Arabic (spoken)" if self.channel == "voice" else self.language,
            "company": {"name": self.company_name, "policies": self.company_policies} if self.company_name else None,
            "project": {"repository": self.project_repository, "base_sha": self.base_sha},
            "scenario": {
                "ticket_key": self.ticket_key,
                "title": self.scenario_title,
                "business_context": self.business_context,
                "task_category": self.task_category,
                "difficulty": self.difficulty,
                "estimated_minutes": self.estimated_minutes,
                "expected_skills": self.expected_skills,
                "learning_objectives": self.learning_objectives,
                "prerequisites": self.prerequisites,
                "public_test_references": self.public_test_references,
            },
            "requirements": {
                "latest_version": self.latest_requirement_version,
                "items": self.requirements_items,
                "acceptance_criteria": self.acceptance_criteria,
                "previous_version_count": len(self.previous_versions),
                "version_changes": self.version_changes,
                "missing_requirements": self.missing_requirements,
                "potential_ambiguities": self.potential_ambiguities,
            },
            "task_state": {
                "existing_task_count": len(self.existing_tasks),
                "active_task": self.active_task,
                "task_already_exists_for_onboarding": self.task_already_exists_for_onboarding,
                "task_status": self.task_status,
                "persisted_priority": self.persisted_priority,
                "persisted_requirement_id": self.persisted_requirement_id,
                "persisted_requirement_version": self.persisted_requirement_version,
                "task_requirements": self.task_requirements,
                "task_acceptance_criteria": self.task_acceptance_criteria,
                "revision_count": self.revision_count,
                "suggested_priority": self.suggested_priority,
                "priority_signals": self.priority_signals,
            },
            "submission_and_reviews": {
                "submission": self.submission,
                "reports_unavailable_reason": self.reports_unavailable_reason,
                "qa_report": self.qa_report,
                "senior_review": self.senior_review,
                "attempt_history": self.attempt_history,
                "review_outcome": self.review_outcome,
                "completion_gate_passed": self.completion_gate_passed,
                "stale_submission": self.stale_submission,
                "requirement_version_mismatch": self.requirement_version_mismatch,
                "unverified_pages": self.unverified_pages,
            },
            "blocker_signals": {
                "observed_blockers": self.observed_blockers,
                "suggested_blocker": self.suggested_blocker,
                "suggested_coworker": self.suggested_coworker,
            },
            "system_capabilities": {
                "deadlines_persisted": self.deadlines_supported,
                "reminders_scheduled": self.reminders_supported,
                "progress_percentages_tracked": self.progress_metrics_supported,
                "one_initial_task_per_session": True,
                "can_create_task_in_this_event": (
                    self.event_type == "session_created"
                    and not self.missing_requirements
                    and not self.task_already_exists_for_onboarding
                ),
            },
        }
