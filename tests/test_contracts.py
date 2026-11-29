from uuid import uuid4
import pytest
from pydantic import ValidationError
from core.contracts import AgentRequest, AgentResult, AgentStreamEvent, QAFinding
from core.registry import default_registry, AgentRegistry
from core.permissions import require
from core.policies import completion_allowed, execution_status, validate_task_transition


def request():
    return AgentRequest(
        request_id=uuid4(),
        session_id=uuid4(),
        user_id=uuid4(),
        target_agent="senior",
        project_id=uuid4(),
        conversation_id=uuid4(),
        correlation_id=uuid4(),
        channel="text",
        message="Explain this code",
    )


def test_registration_and_replacement():
    from agents.senior import entrypoint

    registry = default_registry()
    assert set(registry.roles) == {"client", "pm", "senior", "qa"}
    replacement = AgentRegistry()
    replacement.register("senior", entrypoint)
    registry.register("senior", replacement.get("senior"), replace=True)
    assert registry.get("senior") is entrypoint
    with pytest.raises(ValueError):
        registry.get("unknown")


def test_contract_rejects_unknown_fields_and_invalid_terminals():
    with pytest.raises(ValidationError):
        AgentRequest(**{**request().model_dump(), "is_admin": True})
    with pytest.raises(ValidationError):
        AgentStreamEvent(type="final")
    with pytest.raises(ValidationError):
        AgentResult(
            request_id=uuid4(),
            agent_role="senior",
            status="success",
            reply="x",
            structured_data={},
        )


def test_qa_output_supports_direct_submission_methods_and_evidence_types():
    finding = QAFinding(
        criterion="setdefault(field, value) returns an in-place transform.",
        status="met",
        evaluation_method="static_code_review",
        evidence_type="static_analysis",
        detail="Verified closure mutates doc in-place.",
    )
    res = AgentResult(
        request_id=uuid4(),
        agent_role="qa",
        status="success",
        reply="QA review complete.",
        structured_data={
            "reply": "QA review complete.",
            "explanation": "Evaluated direct submission.",
            "verdict": "passed",
            "evaluation_methods": ["document_review", "static_code_review"],
            "findings": [finding.model_dump(mode="json")],
        },
    )
    assert res.status == "success"


@pytest.mark.parametrize("role", ["client", "pm", "senior", "qa"])
def test_hidden_artifacts_are_not_a_capability(role):
    with pytest.raises(PermissionError):
        require(role, "private_artifacts")


def test_role_permissions():
    with pytest.raises(PermissionError):
        require("client", "read_file")
    with pytest.raises(PermissionError):
        require("client", "submission_content")
    with pytest.raises(PermissionError):
        require("senior", "create_task")
    require("senior", "submission_content")
    require("qa", "submission_content")
    require("pm", "submission_content")


def test_commit_attempt_and_requirement_gates():
    facts = dict(
        qa_status="passed",
        reviewed_sha="a",
        tested_sha="a",
        current_sha="a",
        reviewed_attempt=2,
        tested_attempt=2,
        current_attempt=2,
        review_version=1,
        current_version=1,
        verdict="approved",
        latest_submission=True,
        extraction_status="extracted",
    )
    assert completion_allowed(**facts)
    for field, value in [
        ("current_sha", "b"),
        ("current_attempt", 3),
        ("current_version", 2),
        ("qa_status", "failed"),
        ("latest_submission", False),
        ("verdict", "changes_requested"),
        ("extraction_status", "insufficient_extraction"),
    ]:
        assert not completion_allowed(**{**facts, field: value})


def test_validated_task_transitions():
    assert validate_task_transition("assigned", "submitted")
    assert validate_task_transition("submitted", "under_review")
    assert validate_task_transition("under_review", "changes_requested")
    assert validate_task_transition("changes_requested", "resubmitted")
    assert validate_task_transition("resubmitted", "under_review")
    assert validate_task_transition("under_review", "completed")
    assert not validate_task_transition("completed", "assigned")


@pytest.mark.parametrize(
    "code,tests,failures,errors,status",
    [
        (0, 3, 0, 0, "passed"),
        (1, 3, 1, 0, "failed"),
        (5, 0, 0, 0, "infrastructure_error"),
        (0, 0, 0, 0, "infrastructure_error"),
        (2, 3, 0, 1, "infrastructure_error"),
    ],
)
def test_real_runner_status_classification(code, tests, failures, errors, status):
    assert execution_status(code, tests, failures, errors) == status
