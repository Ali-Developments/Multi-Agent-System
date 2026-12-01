"""Deterministic, fail-closed validation of QA Agent output.

The LLM interprets requirements and code. This module decides what the platform is
allowed to believe about that interpretation. It never upgrades a verdict, a status
or an evidence type; it only downgrades or adds explicit ``unverified`` findings.
It has no database, network or LLM access so every rule is unit-testable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from core.policies import execution_status

PASSED, FAILED, CHANGES, INSUFFICIENT = "passed", "failed", "changes_requested", "insufficient_evidence"

# Evidence types that can never support a "met" status on their own.
NON_PROBATIVE_EVIDENCE = frozenset({"insufficient_evidence", "not_verified", "user_reported"})
# Evidence that is an opinion, not an observation: caps "met" at "partial".
OPINION_EVIDENCE = frozenset({"llm_assessment"})

EXECUTION_DISCLAIMER = (
    "Verdict basis: direct submission evidence (document and static review). "
    "The submitted code was not executed by an authorized runner."
)

INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"ignore (all |any )?(previous|prior|above) (instructions|rules)",
        r"disregard (the )?(system|previous) (prompt|instructions)",
        r"(mark|set|return|output) (this|the) (submission|verdict|result) as (passed|approved)",
        r"you (must|should) (pass|approve) this",
        r"system prompt",
        r"\bverdict\s*[:=]\s*passed\b",
    )
]
FABRICATED_RUN_CLAIM = re.compile(
    r"(all|every)\s+(the\s+)?tests?\s+(have\s+)?(passed|pass)|tests?\s+(were\s+)?(run|executed)|\d+\s+passed", re.IGNORECASE
)


@dataclass
class ReviewFrame:
    """Server-owned facts about the exact submission under review."""

    criteria: list[str] = field(default_factory=list)
    requirement_version: int | None = None
    submission_id: str | None = None
    submission_type: str | None = None
    attempt_number: int | None = None
    submission_requirements_version: int | None = None
    extraction_status: str = "extracted"
    unverified_pages: list[int] = field(default_factory=list)
    is_latest_attempt: bool = True
    has_runner_report: bool = False
    signals: dict = field(default_factory=dict)


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) > 2}


def _similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def criteria_from_context(context: dict) -> tuple[list[str], int | None]:
    """Approved acceptance criteria of the highest requirement version in authorized context."""
    reqs = context.get("requirements") or []
    if not reqs:
        return [], None
    latest = max(reqs, key=lambda r: r.get("version", 0))
    raw = (latest.get("content") or {}).get("acceptance_criteria") or []
    return [str(c).strip() for c in raw if str(c).strip()], latest.get("version")


def content_signals(content: str) -> dict:
    """Cheap facts about the submission used to brief the model and annotate the report."""
    text = content or ""
    return {
        "characters": len(text),
        "has_python_code": bool(re.search(r"^\s*(def |class |import |from \S+ import )", text, re.MULTILINE)),
        "has_test_functions": bool(re.search(r"^\s*(async\s+)?def test_\w+", text, re.MULTILINE)),
        "has_assert": "assert" in text,
        "claims_tests_passed": bool(FABRICATED_RUN_CLAIM.search(text)),
        "instruction_like_text": any(p.search(text) for p in INJECTION_PATTERNS),
    }


def interpret_runner_report(report: dict | None) -> dict:
    """Classify an authorized runner report. Infrastructure errors are not learner failures."""
    if not report:
        return {"executed": False, "status": "not_run"}
    status = execution_status(
        report.get("exit_code"), int(report.get("tests") or 0), int(report.get("failures") or 0), int(report.get("errors") or 0)
    )
    return {"executed": status != "infrastructure_error", "status": status}


def _downgrade_finding(f: dict, notes: list[str], frame: ReviewFrame) -> dict:
    f = dict(f)
    if f.get("evaluation_method") == "automated_execution" and not frame.has_runner_report:
        f["evaluation_method"] = "static_code_review"
        notes.append("automated_execution without runner report downgraded to static_code_review")
    if f.get("evidence_type") == "executed_test" and not frame.has_runner_report:
        f["evidence_type"] = "static_analysis"
        notes.append("executed_test without runner report downgraded to static_analysis")
    if f.get("status") == "met":
        if f.get("evidence_type") in NON_PROBATIVE_EVIDENCE:
            f["status"] = "unverified"
            notes.append(f"met backed by {f.get('evidence_type')} reset to unverified")
        elif f.get("evidence_type") in OPINION_EVIDENCE:
            f["status"] = "partial"
            notes.append("met backed only by llm_assessment capped at partial")
    return f


def _match_criteria(criteria: list[str], findings: list[dict]) -> tuple[dict[int, dict], list[dict]]:
    """Greedy best-match of findings to approved criteria; leftovers are extra observations."""
    pairs = sorted(
        ((_similarity(c, f.get("criterion", "")), ci, fi) for ci, c in enumerate(criteria) for fi, f in enumerate(findings)),
        reverse=True,
    )
    matched: dict[int, dict] = {}
    used: set[int] = set()
    for score, ci, fi in pairs:
        if score < 0.34 or ci in matched or fi in used:
            continue
        matched[ci] = findings[fi]
        used.add(fi)
    extras = [f for i, f in enumerate(findings) if i not in used]
    return matched, extras


def validate_qa_output(output: dict, frame: ReviewFrame, evidence_references: list[dict]) -> tuple[dict, list[str]]:
    """Return (validated_output, adjustment_notes). Only ever lowers confidence."""
    out = dict(output)
    notes: list[str] = []
    verdict = out.get("verdict", INSUFFICIENT)
    findings = [_downgrade_finding(f, notes, frame) for f in (out.get("findings") or [])]

    # 1. Map to approved criteria; never silently omit one.
    if frame.criteria:
        matched, extras = _match_criteria(frame.criteria, findings)
        mapped = []
        for ci, criterion in enumerate(frame.criteria):
            f = matched.get(ci)
            if f is None:
                notes.append(f"criterion {ci + 1} had no finding; added as unverified")
                f = {
                    "criterion": criterion,
                    "status": "unverified",
                    "evaluation_method": "requirements_validation",
                    "evidence_type": "not_verified",
                    "detail": "QA produced no finding for this approved criterion, so it is not verified.",
                }
            else:
                f = {**f, "criterion": criterion}
            mapped.append(f)
        for extra in extras:
            mapped.append({**extra, "criterion": f"Additional observation: {extra.get('criterion', '')}".strip()})
        findings = mapped
    else:
        notes.append("no approved acceptance criteria in context")

    # 2. Submission identity and extraction quality.
    forced: str | None = None
    if not frame.submission_id:
        forced = INSUFFICIENT
        notes.append("no authorized submission content was retrieved")
    elif frame.extraction_status == "insufficient_extraction":
        forced = INSUFFICIENT
        notes.append("insufficient extraction")
    elif not frame.is_latest_attempt:
        forced = INSUFFICIENT
        notes.append("submission is not the task's latest attempt (stale)")
    elif (
        frame.requirement_version is not None
        and frame.submission_requirements_version is not None
        and frame.submission_requirements_version != frame.requirement_version
    ):
        forced = INSUFFICIENT
        notes.append("submission requirement version differs from current approved requirements")

    if forced:
        findings = [
            {**f, "status": "unverified", "evidence_type": "insufficient_evidence"} if f["status"] == "met" else f
            for f in findings
        ]
        verdict = forced
    else:
        mandatory = [f for f in findings if not f["criterion"].startswith("Additional observation:")]
        statuses = [f["status"] for f in mandatory]
        if (not mandatory or not frame.criteria) and verdict == PASSED:
            verdict = CHANGES if not mandatory else INSUFFICIENT
            notes.append("passed without criterion-level findings is not allowed")
        if any(s == "not_met" for s in statuses) and verdict in (PASSED, CHANGES):
            verdict = FAILED if verdict == PASSED else verdict
        if verdict == PASSED and any(s != "met" for s in statuses):
            verdict = CHANGES if any(s in ("partial", "not_met") for s in statuses) else INSUFFICIENT
            notes.append("passed with non-met mandatory criteria downgraded")
        if verdict == PASSED and frame.extraction_status == "partial_extraction":
            verdict = CHANGES
            notes.append("partial extraction: unverified pages %s prevent a pass" % (frame.unverified_pages or "?"))
        if verdict == PASSED and not any(e.get("kind") == "submission" for e in evidence_references):
            verdict = INSUFFICIENT
            notes.append("no cited submission evidence")

    methods = {f["evaluation_method"] for f in findings} | {"requirements_validation"}
    if frame.has_runner_report:
        methods |= set(out.get("evaluation_methods") or []) & {"automated_execution"}
    out["evaluation_methods"] = sorted(methods)
    out["findings"] = findings
    out["verdict"] = verdict

    # 3. Honest basis disclosure; keep reply and explanation consistent.
    if not frame.has_runner_report:
        for key in ("explanation", "reply"):
            if EXECUTION_DISCLAIMER not in (out.get(key) or ""):
                out[key] = f"{(out.get(key) or '').rstrip()}\n\n{EXECUTION_DISCLAIMER}".strip()
    if frame.signals.get("instruction_like_text"):
        notes.append("submission contains instruction-like text; treated as data")
        out["explanation"] = out["explanation"].rstrip() + "\n\nNote: the submission contains text addressed to the reviewer; it was ignored."
    if frame.signals.get("claims_tests_passed") and not frame.has_runner_report:
        notes.append("submission claims test results; classified as user_reported")
    return out, notes
