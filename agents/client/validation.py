"""Deterministic guards between the LLM decision and the shared ``ClientOutput`` contract.

Everything that must not depend on model judgement lives here: requirement references,
change-proposal shape, no-code replies, no claims of persisted changes, and voice-safe
plain text. None of this mutates shared state.
"""

import re

from agents.client.requirements import RequirementCatalog
from agents.client.schemas import ClientDecision
from core.contracts import ClientOutput, Evidence, ProposedEvent

ARABIC = re.compile(r"[؀-ۿ]")
FENCED_CODE = re.compile(r"```.*?(```|$)", re.DOTALL)
CODE_LINE = re.compile(
    r"^\s*(def |class |import |from \S+ import |return\b|lambda\b|for .+:\s*$|if .+:\s*$|"
    r"\w+\s*=\s*lambda\b|@\w+)"
)
# Statements that would claim the authoritative backend changed something.
PERSISTED_CLAIM = re.compile(
    r"(i|we)\s*(have|'ve)\s*(updated|changed|modified|approved|added|saved|persisted)\b"
    r"|\b(has|have) been (updated|changed|modified|approved|added|saved)\b"
    r"|\bis now (approved|updated|part of the requirements)\b"
    r"|تم\s*(تحديث|تعديل|اعتماد|إضافة|اضافة|حفظ)"
    r"|(حدثت|عدلت|اعتمدت)\s*(المتطلب|الريكوايرمنت)",
    re.IGNORECASE,
)

PENDING_NOTICE = {
    "en": "This is only a proposal: it is not an approved requirement until the change is reviewed "
    "and approved through the project's change process, so please keep working to the current "
    "approved requirements for now.",
    "ar": "ده لسه اقتراح بس، ومش متطلب معتمد غير لما يتراجع ويتوافق عليه من خلال إجراءات التغيير "
    "في المشروع، فكمّل شغلك على المتطلبات المعتمدة الحالية لحد ما يتأكد.",
}
NO_CODE_FALLBACK = {
    "en": "I can explain what the business needs and why, but the implementation itself is your part "
    "of the work. Tell me which behaviour you are unsure about and I will clarify the expected outcome.",
    "ar": "أقدر أشرحلك البيزنس محتاج إيه وليه، لكن الكود نفسه ده شغلك إنت. قولّي إيه السلوك اللي "
    "مش متأكد منه وأنا أوضحلك النتيجة المتوقعة.",
}

MAX_PROPOSALS = 1


def language_for(channel: str, message: str) -> str:
    if channel == "voice":
        return "ar"
    return "ar" if ARABIC.search(message or "") else "en"


def strip_code(text: str) -> tuple[str, bool]:
    cleaned = FENCED_CODE.sub("", text)
    lines = cleaned.splitlines()
    kept = [line for line in lines if not CODE_LINE.match(line)]
    removed = cleaned != text or len(kept) != len(lines)
    return "\n".join(kept).strip(), removed


def strip_persisted_claims(text: str) -> tuple[str, bool]:
    sentences = re.split(r"(?<=[.!?؟\n])\s+", text)
    kept = [s for s in sentences if not PERSISTED_CLAIM.search(s)]
    return " ".join(kept).strip(), len(kept) != len(sentences)


def to_spoken(text: str) -> str:
    """Plain spoken text for the shared voice engine: no Markdown, JSON or bullet syntax."""
    text = FENCED_CODE.sub("", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # links -> label
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*([-*+•]|\d+[.)])\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"(\*\*|\*)(.+?)\1", r"\2", text)
    text = re.sub(r"[{}\[\]|<>#*`]", " ", text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    spoken = ""
    for ln in lines:
        if spoken and not spoken.endswith((".", "!", "?", "؟", "،", ":")):
            spoken += "."
        spoken += (" " if spoken else "") + ln
    return re.sub(r"[ \t]{2,}", " ", spoken).strip()


def find_problems(decision: ClientDecision, catalog: RequirementCatalog, event_type: str) -> list[str]:
    """Problems the model is asked to fix in its single repair attempt."""
    problems = []
    unknown = [r for r in decision.requirement_refs if r.strip().upper() not in catalog.items]
    if unknown:
        problems.append(f"Unknown requirement_refs {unknown}; use only {catalog.refs}.")
    valid_refs = catalog.resolve(decision.requirement_refs)
    if decision.answer_status == "confirmed" and not valid_refs:
        problems.append(
            'answer_status "confirmed" requires at least one valid requirement_ref; otherwise use '
            '"interpretation" or "unknown".'
        )
    if decision.answer_status == "unknown" and not decision.open_question:
        problems.append('answer_status "unknown" requires open_question describing what is undecided.')
    if event_type == "session_created":
        if decision.intent != "kickoff":
            problems.append('session_created must use intent "kickoff".')
        missing = [r for r in catalog.refs if r not in {i.ref for i in valid_refs}]
        if missing:
            problems.append(f"Kickoff must present every approved item; missing {missing}.")
        if decision.change_proposal:
            problems.append(
                "Kickoff communicates only the original approved requirements; no change_proposal."
            )
    proposal = decision.change_proposal
    if proposal:
        target = proposal.target_ref.strip().upper()
        if target != "NEW" and target not in catalog.items:
            problems.append(f'change_proposal.target_ref must be one of {catalog.refs} or "NEW".')
        if decision.intent not in ("change_request", "clarification"):
            problems.append("change_proposal is only allowed for change_request or clarification intents.")
    if strip_code(decision.reply)[1]:
        problems.append("reply must not contain source code; describe business behaviour instead.")
    if strip_persisted_claims(decision.reply)[1]:
        problems.append(
            "reply must not claim that any requirement was updated, approved or saved; you can only propose."
        )
    return problems


def finalize(
    decision: ClientDecision,
    catalog: RequirementCatalog,
    *,
    event_type: str,
    channel: str,
    language: str,
    allowed_evidence: list[dict],
    request_id: str,
) -> tuple[ClientOutput, list[ProposedEvent]]:
    """Apply hard fixes (never trusting the model) and map to the shared contract."""
    items = catalog.resolve(decision.requirement_refs)
    if event_type == "session_created":
        items = list(catalog.items.values())  # kickoff always cites the full approved set
    refs = [i.ref for i in items]

    reply, code_removed = strip_code(decision.reply)
    reply, _ = strip_persisted_claims(reply)
    if code_removed or not reply:
        # Whatever survives of a code-leaking reply is followed by the business redirect.
        reply = f"{reply}\n\n{NO_CODE_FALLBACK[language]}".strip()

    proposal = decision.change_proposal
    if proposal is not None:
        target = proposal.target_ref.strip().upper()
        if (
            event_type == "session_created"
            or decision.intent not in ("change_request", "clarification")
            or (target != "NEW" and target not in catalog.items)
            or catalog.latest_id is None
        ):
            proposal = None

    events: list[ProposedEvent] = []
    clarification = decision.clarified_expectation
    if proposal is not None:
        target = proposal.target_ref.strip().upper()
        existing = catalog.items.get(target)
        events.append(
            ProposedEvent(
                type="clarification",
                data={
                    "kind": "requirement_change_proposal",
                    "status": "proposed_pending_approval",
                    "source_request_id": request_id,
                    "based_on_requirement_id": catalog.latest_id,
                    "based_on_requirement_version": catalog.latest_version,
                    "target_ref": target,
                    "existing_requirement": existing.text if existing else None,
                    "change_type": proposal.change_type,
                    "proposed_change": proposal.proposed_change,
                    "business_justification": proposal.business_justification,
                    "priority": proposal.priority,
                    "impact": proposal.impact,
                    "existing_work_may_need_revision": proposal.existing_work_may_need_revision,
                },
            )
        )
        if catalog.latest_id not in [i.requirement_id for i in items]:
            items = items + [i for i in catalog.items.values() if i.requirement_id == catalog.latest_id][:1]
        reply = f"{reply}\n\n{PENDING_NOTICE[language]}"
        clarification = f"Proposed change (pending approval) to {target}: {proposal.proposed_change}"
    elif decision.answer_status == "unknown" and decision.open_question:
        events.append(
            ProposedEvent(
                type="clarification",
                data={
                    "kind": "open_question",
                    "status": "unresolved",
                    "source_request_id": request_id,
                    "related_refs": refs,
                    "question": decision.open_question,
                },
            )
        )
        clarification = (
            clarification or f"Open question (not decided by approved requirements): {decision.open_question}"
        )

    if channel == "voice":
        reply = to_spoken(reply) or NO_CODE_FALLBACK["ar"]

    requirement_ids = []
    for item in items:
        if item.requirement_id not in requirement_ids:
            requirement_ids.append(item.requirement_id)

    allowed = {(e["kind"], e["reference"]) for e in allowed_evidence}
    evidence = [
        Evidence(**e)
        for e in allowed_evidence
        if e["kind"] == "scenario" or (e["kind"] == "requirement" and e["reference"] in requirement_ids)
    ]
    # Any requirement id we emit must have been retrieved through services.context().
    requirement_ids = [r for r in requirement_ids if ("requirement", r) in allowed]

    output = ClientOutput(
        reply=reply[:24000],
        evidence=evidence,
        requirement_ids=requirement_ids,
        clarification=clarification,
    )
    return output, events
