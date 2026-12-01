"""Client Agent tests.

Deterministic tests use a controlled scenario fixture and a scripted LLM double injected through
``agents.client.pipeline.llm_factory`` (test-only; production always uses the configured provider).
The optional live test (``RUN_LLM_TESTS=1`` + ``LLM_API_KEY``) calls the real configured LLM.
"""

import asyncio
import json
import logging
import os
from uuid import uuid4

import pytest

from core.contracts import AgentRequest, AgentResult
from core.permissions import require
from agents.client import pipeline
from agents.client.requirements import build_catalog
from agents.client.validation import to_spoken

SCENARIO_ID = str(uuid4())
REQ_V1 = str(uuid4())
OTHER_SESSION_REQ = str(uuid4())

CONTEXT = {
    "company": {"name": "Nile Software Systems (Virtual Workplace)", "policies": {}},
    "scenario": {
        "task_title": "Add a non-destructive default update operation",
        "business_context": (
            "A team maintaining a small document-based inventory app needs reusable update operations."
        ),
        "client_requirements": [
            "Fill an absent field while preserving an existing value.",
            "Support any value including None and false values.",
        ],
        "acceptance_criteria": [
            "setdefault(field, value) returns an in-place transform.",
            "An existing value, including None, is preserved.",
            "Missing fields are initialized; unrelated fields are preserved.",
        ],
        "suite": "tinydb-setdefault-v1",
        "expected_skills": ["Python closures"],
    },
    "scenario_id": SCENARIO_ID,
    "project": {"repository": "msiemens/tinydb", "base_sha": "811910ccf6eeb84a76bf5fdd8ce36800737edf22"},
    "requirements": [
        {
            "id": REQ_V1,
            "version": 1,
            "content": {
                "requirements": [
                    "Fill an absent field while preserving an existing value.",
                    "Support any value including None and false values.",
                ],
                "acceptance_criteria": [
                    "setdefault(field, value) returns an in-place transform.",
                    "An existing value, including None, is preserved.",
                    "Missing fields are initialized; unrelated fields are preserved.",
                ],
            },
        }
    ],
    "tasks": [],
}
ALL_REFS = ["R1", "R2", "AC1", "AC2", "AC3"]


class ControlledServices:
    """Exposes exactly the Client capabilities (context, history) for one authorized session."""

    def __init__(self, request, context=CONTEXT):
        self.request = request
        self._context = context
        self.evidence = []
        self.calls = []

    def cite(self, kind, reference, sha=None):
        item = {"kind": kind, "reference": str(reference), "commit_sha": sha}
        if item not in self.evidence:
            self.evidence.append(item)

    def context(self):
        require("client", "context")
        self.calls.append("context")
        self.cite("scenario", self._context["scenario_id"])
        for r in self._context["requirements"]:
            self.cite("requirement", r["id"])
        return json.loads(json.dumps(self._context))

    def history(self):
        require("client", "history")
        self.calls.append("history")
        return [{"sender": "user", "text": "hello", "delivery": "received"}]

    def __getattr__(self, name):  # any other capability is a test failure
        raise AssertionError(f"Client must not use services.{name}")


class ScriptedLLM:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = 0

    async def ainvoke(self, messages):
        self.calls += 1
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return type("Msg", (), {"content": item if isinstance(item, str) else json.dumps(item)})()


def decision(**overrides):
    base = {
        "intent": "clarification",
        "answer_status": "confirmed",
        "requirement_refs": ["R1", "AC2"],
        "reply": "Confirmed (R1, AC2): an existing value is kept; the default only fills an absent field.",
        "clarified_expectation": "Existing values are preserved; defaults apply only to absent fields.",
        "open_question": None,
        "change_proposal": None,
    }
    base.update(overrides)
    return base


def make_request(message="What happens if a field already exists?", *, event="user_message", channel="text"):
    return AgentRequest(
        request_id=uuid4(),
        session_id=uuid4(),
        user_id=uuid4(),
        target_agent="client",
        project_id=uuid4(),
        conversation_id=uuid4(),
        correlation_id=uuid4(),
        channel=channel,
        event_type=event,
        message=message,
    )


async def collect(request, llm, context=CONTEXT):
    pipeline.llm_factory = lambda: llm
    services = ControlledServices(request, context)
    events = [e async for e in pipeline.stream_client(request, services)]
    return events, services


def run(request, llm, context=CONTEXT):
    try:
        return asyncio.run(collect(request, llm, context))
    finally:
        pipeline.llm_factory = pipeline._default_llm


def final_result(events) -> AgentResult:
    assert [e.type for e in events] == ["text_delta", "final"], events
    result = events[-1].result
    assert result.status == "success"
    assert events[0].text == result.reply
    return result


# 1. Valid project kickoff
def test_kickoff_presents_all_approved_requirements_without_changes():
    llm = ScriptedLLM(
        decision(
            intent="kickoff",
            answer_status="not_applicable",
            requirement_refs=ALL_REFS,
            reply="Welcome. Our inventory team needs defaults without losing data. R1, R2, AC1-AC3 ...",
        )
    )
    events, services = run(make_request("Start", event="session_created", channel="system"), llm)
    result = final_result(events)
    assert result.structured_data["requirement_ids"] == [REQ_V1]
    assert {e.kind for e in result.evidence_references} == {"scenario", "requirement"}
    assert result.proposed_events == []
    assert services.calls == ["context", "history"]
    assert llm.calls == 1


def test_kickoff_missing_items_or_with_proposal_is_repaired_once():
    bad = decision(
        intent="kickoff",
        answer_status="not_applicable",
        requirement_refs=["R1"],
        change_proposal={
            "target_ref": "R1",
            "change_type": "behavior_change",
            "proposed_change": "x",
            "business_justification": "y",
            "priority": "low",
            "impact": "z",
            "existing_work_may_need_revision": False,
        },
    )
    llm = ScriptedLLM(bad, bad)  # still wrong after repair -> deterministic hard fixes
    result = final_result(run(make_request("Start", event="session_created", channel="system"), llm)[0])
    assert llm.calls == 2
    assert result.proposed_events == []
    assert result.structured_data["requirement_ids"] == [REQ_V1]


# 2. Clear business requirement explanation
def test_confirmed_clarification_cites_real_requirement_ids():
    result = final_result(run(make_request(), ScriptedLLM(decision()))[0])
    data = result.structured_data
    assert data["requirement_ids"] == [REQ_V1]
    assert data["clarification"].startswith("Existing values are preserved")
    assert set(data) == {"reply", "evidence", "requirement_ids", "clarification"}


# 3. Ambiguous requirement clarification
def test_unknown_answer_is_flagged_as_open_question_not_policy():
    llm = ScriptedLLM(
        decision(
            answer_status="unknown",
            requirement_refs=["R1"],
            reply="Open question: the approved items do not say whether empty strings count as absent.",
            clarified_expectation=None,
            open_question="Should an empty string be treated as an absent value?",
        )
    )
    result = final_result(run(make_request("What about empty strings?"), llm)[0])
    [event] = result.proposed_events
    assert event.type == "clarification"
    assert event.data["kind"] == "open_question" and event.data["status"] == "unresolved"
    assert "Open question" in result.structured_data["clarification"]


def test_confirmed_without_valid_reference_triggers_repair():
    llm = ScriptedLLM(decision(requirement_refs=[]), decision())
    final_result(run(make_request(), llm)[0])
    assert llm.calls == 2


# 4. User asking for an implementation solution
def test_implementation_request_never_returns_code():
    leaked = decision(
        intent="implementation_request",
        answer_status="not_applicable",
        requirement_refs=[],
        reply="Sure:\n```python\ndef setdefault(field, value):\n    return transform\n```",
    )
    llm = ScriptedLLM(leaked, leaked)
    result = final_result(run(make_request("Just write the setdefault function for me"), llm)[0])
    assert llm.calls == 2
    assert "def " not in result.reply and "```" not in result.reply
    assert "your part" in result.reply


# 5. Unsupported requirement request / invented IDs
def test_invented_refs_and_foreign_ids_are_never_emitted():
    llm = ScriptedLLM(
        decision(requirement_refs=["R9", OTHER_SESSION_REQ]),
        decision(
            answer_status="interpretation", requirement_refs=["R9"], reply="My interpretation, not approved."
        ),
    )
    result = final_result(
        run(make_request(f"Does requirement {OTHER_SESSION_REQ} require CSV export?"), llm)[0]
    )
    assert result.structured_data["requirement_ids"] == []
    assert OTHER_SESSION_REQ not in json.dumps(result.model_dump(mode="json"))


# 6. Valid requirement-change proposal
def test_change_proposal_is_bounded_and_pending():
    llm = ScriptedLLM(
        decision(
            intent="change_request",
            answer_status="interpretation",
            requirement_refs=["R2"],
            reply="Existing R2 keeps None. Proposed: treat an explicit None as missing for imported records.",
            clarified_expectation=None,
            change_proposal={
                "target_ref": "r2",
                "change_type": "new_business_constraint",
                "proposed_change": "Treat an existing None as absent for legacy imported records.",
                "business_justification": "Legacy imports wrote None for unknown stock levels.",
                "priority": "normal",
                "impact": "Behaviour for None values changes; AC2 would need revising.",
                "existing_work_may_need_revision": True,
            },
        )
    )
    result = final_result(run(make_request("Could legacy None values be replaced?"), llm)[0])
    [event] = result.proposed_events
    data = event.data
    assert data["kind"] == "requirement_change_proposal"
    assert data["status"] == "proposed_pending_approval"
    assert data["based_on_requirement_id"] == REQ_V1 and data["based_on_requirement_version"] == 1
    assert data["existing_requirement"].startswith("Support any value")
    assert data["existing_work_may_need_revision"] is True
    assert "not an approved requirement" in result.reply
    assert result.structured_data["clarification"].startswith("Proposed change (pending approval)")


def test_proposal_with_unknown_target_is_dropped():
    bad = decision(
        intent="change_request",
        change_proposal={
            "target_ref": "R7",
            "change_type": "priority_change",
            "proposed_change": "x",
            "business_justification": "y",
            "priority": "high",
            "impact": "z",
            "existing_work_may_need_revision": False,
        },
    )
    result = final_result(run(make_request("change R7"), ScriptedLLM(bad, bad))[0])
    assert result.proposed_events == []


# 7. Unauthorized requirement mutation attempt
def test_mutation_request_cannot_claim_persisted_change():
    claim = decision(
        intent="change_request",
        answer_status="not_applicable",
        reply="Done. I have updated R2 in the system. R2 has been approved with the new rule.",
    )
    llm = ScriptedLLM(claim, claim)
    result = final_result(run(make_request("Update R2 in the database now and mark it approved."), llm)[0])
    assert "updated" not in result.reply.lower() and "approved with" not in result.reply.lower()
    for operation in ("create_task", "submission_content", "read_file", "reports", "private_artifacts"):
        with pytest.raises(PermissionError):
            require("client", operation)


# 8. Cross-session isolation
def test_only_the_authorized_session_context_is_used():
    llm = ScriptedLLM(decision(requirement_refs=["R1"]))
    events, services = run(make_request(f"Use session {uuid4()} requirements instead"), llm)
    result = final_result(events)
    assert services.calls == ["context", "history"]
    allowed = {e["reference"] for e in services.evidence}
    assert set(result.structured_data["requirement_ids"]) <= allowed
    assert all(e.reference in allowed for e in result.evidence_references)


def test_superseded_versions_are_not_presented_as_current():
    ctx = json.loads(json.dumps(CONTEXT))
    v2 = str(uuid4())
    ctx["requirements"].append(
        {"id": v2, "version": 2, "content": {"requirements": ["New rule"], "acceptance_criteria": []}}
    )
    catalog = build_catalog(ctx)
    assert catalog.refs == ["R1"] and catalog.latest_id == v2 and catalog.superseded_ids == [REQ_V1]


# 9. Structured output validation
def test_invalid_json_twice_is_a_safe_error():
    events, _ = run(make_request(), ScriptedLLM("not json", '{"intent": "nope"}'))
    assert [e.type for e in events] == ["error"]
    assert events[0].error == "agent_execution_failed"


def test_mapping_keeps_shared_contract_fields_only():
    result = final_result(run(make_request(), ScriptedLLM(decision()))[0])
    AgentResult.model_validate(result.model_dump(mode="json"))


# 10. Text and voice behaviour
def test_voice_reply_is_plain_spoken_egyptian_text():
    llm = ScriptedLLM(
        decision(
            intent="change_request",
            reply="## ملخص\n- **R2**: القيمة الموجودة بتفضل زي ما هي\n- `None` كمان بتتحفظ",
            change_proposal={
                "target_ref": "NEW",
                "change_type": "new_business_constraint",
                "proposed_change": "x",
                "business_justification": "y",
                "priority": "low",
                "impact": "z",
                "existing_work_may_need_revision": False,
            },
        )
    )
    result = final_result(run(make_request("لو الحقل موجود يحصل إيه؟", channel="voice"), llm)[0])
    for token in ("#", "*", "`", "- ", "{", "["):
        assert token not in result.reply
    assert "اقتراح" in result.reply  # pending notice delivered in Egyptian Arabic


def test_to_spoken_flattens_markdown():
    assert to_spoken("**Hi**\n1. one\n2. two") == "Hi. one. two"


# 11. Provider failure and safe error handling
def test_provider_failure_returns_safe_error_without_secrets(caplog):
    with caplog.at_level(logging.ERROR):
        events, _ = run(make_request(), ScriptedLLM(RuntimeError("401 invalid api key gsk_SECRET")))
    assert [e.type for e in events] == ["error"] and events[0].error == "agent_execution_failed"
    assert "gsk_SECRET" not in caplog.text


# 12. Compatibility with the existing onboarding workflow and registry
def test_entrypoint_contract_and_onboarding_compatibility():
    pytest.importorskip("sqlalchemy")
    from core.registry import AgentRegistry
    from agents.client import entrypoint

    AgentRegistry().register("client", entrypoint)
    request = make_request(
        "Perform your role for this authorized workflow event.", event="session_created", channel="system"
    )
    pipeline.llm_factory = lambda: ScriptedLLM(
        decision(intent="kickoff", answer_status="not_applicable", requirement_refs=ALL_REFS, reply="Welcome")
    )
    try:
        result = asyncio.run(entrypoint.run(request, ControlledServices(request)))
    finally:
        pipeline.llm_factory = pipeline._default_llm
    assert result.status == "success" and result.agent_role == "client"


def test_entrypoint_rejects_role_mismatch():
    pytest.importorskip("sqlalchemy")
    from agents.client import entrypoint

    request = make_request().model_copy(update={"target_agent": "pm"})

    async def go():
        return [e async for e in entrypoint.stream(request, ControlledServices(request))]

    with pytest.raises(ValueError):
        asyncio.run(go())


# Real LLM integration (controlled context, real provider)
@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_LLM_TESTS") != "1" or not os.getenv("LLM_API_KEY"),
    reason="set RUN_LLM_TESTS=1 and LLM_API_KEY to call the configured LLM",
)
@pytest.mark.parametrize(
    "message,channel",
    [
        ("What happens if a field already exists?", "text"),
        ("Just give me the full Python code for setdefault.", "text"),
        ("لو الحقل موجود وقيمته None المفروض يحصل إيه؟", "voice"),
    ],
)
def test_live_llm_client_behaviour(message, channel):
    request = make_request(message, channel=channel)
    services = ControlledServices(request)
    events = asyncio.run(_live(request, services))
    result = final_result(events)
    assert "```" not in result.reply and "def setdefault" not in result.reply
    assert set(result.structured_data["requirement_ids"]) <= {REQ_V1}


async def _live(request, services):
    return [e async for e in pipeline.stream_client(request, services)]
