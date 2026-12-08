"""Evidence-based developer assessment supporting direct PDF/text submissions and executed suites."""

WEIGHTS = {
    "functional_correctness": 35,
    "code_quality": 20,
    "testing": 15,
    "problem_solving": 15,
    "communication": 10,
    "workflow_discipline": 5,
}


def assess(test_run, review, submission=None):
    categories = {
        name: {"weight": weight, "score": None, "status": "insufficient_evidence", "evidence": []}
        for name, weight in WEIGHTS.items()
    }
    strengths = []
    weaknesses = []
    recommendations = []
    evidence_refs = []

    if submission is not None:
        evidence_refs.append({"kind": "submission", "id": str(submission.id), "type": submission.submission_type, "attempt": submission.attempt_number})

    qa_result = (test_run.result or {}) if test_run else {}
    qa_findings = qa_result.get("findings") or []
    qa_methods = qa_result.get("evaluation_methods") or []
    is_executed_suite = "automated_execution" in qa_methods or (
        test_run is not None and "counts" in qa_result and "verdict" not in qa_result
    )

    if test_run is not None:
        evidence_refs.append({"kind": "qa_report", "id": str(test_run.id), "status": test_run.status})
        if is_executed_suite and test_run.status in ("passed", "failed"):
            categories["functional_correctness"].update(
                score=100 if test_run.status == "passed" else 0,
                status="observed_suite_only",
                evidence=[str(test_run.id)],
            )
        elif qa_findings:
            total = len(qa_findings)
            met = sum(1 for f in qa_findings if f.get("status") == "met")
            partial = sum(1 for f in qa_findings if f.get("status") == "partial")
            doc_score = round(((met + 0.5 * partial) / total) * 100) if total else None
            categories["functional_correctness"].update(
                score=doc_score,
                status="document_assessed_unexecuted",
                evidence=[str(test_run.id)],
            )
            test_findings = [
                f for f in qa_findings
                if f.get("evaluation_method") in ("test_plan_review", "automated_execution")
                or "test" in (f.get("criterion", "") + " " + f.get("detail", "")).lower()
            ]
            if test_findings:
                t_met = sum(1 for f in test_findings if f.get("status") == "met")
                t_partial = sum(1 for f in test_findings if f.get("status") == "partial")
                categories["testing"].update(
                    score=round(((t_met + 0.5 * t_partial) / len(test_findings)) * 100),
                    status="document_evidence",
                    evidence=[str(test_run.id)],
                )
        elif test_run.status in ("passed", "failed"):
            categories["functional_correctness"].update(
                score=100 if test_run.status == "passed" else 25,
                status="document_assessed_unexecuted",
                evidence=[str(test_run.id)],
            )

        for f in qa_findings:
            crit = f.get("criterion", "Criterion")
            if f.get("status") == "met":
                strengths.append(f"QA verified criterion met ({f.get('evidence_type', 'document_evidence')}): {crit}")
            elif f.get("status") in ("not_met", "partial"):
                weaknesses.append(f"QA criterion {f.get('status')}: {crit} — {f.get('detail', '')}")
                recommendations.append(f"Address QA finding for '{crit}': {f.get('detail', '')}")

    if review is not None:
        evidence_refs.append({"kind": "senior_review", "id": str(review.id), "verdict": review.verdict})
        review_findings = (review.findings or {}).get("findings") or []
        cq_score = 90 if review.verdict == "approved" else (55 if review.verdict == "changes_requested" else None)
        categories["code_quality"].update(
            score=cq_score,
            status="senior_review_evidence",
            evidence=[str(review.id)],
        )
        categories["problem_solving"].update(
            score=88 if review.verdict == "approved" else (50 if review.verdict == "changes_requested" else None),
            status="senior_review_evidence",
            evidence=[str(review.id)],
        )
        if review.verdict == "approved":
            strengths.append("Senior Engineer approved implementation structure, edge-case coverage, and convention alignment.")
        else:
            for item in review_findings:
                weaknesses.append(f"Senior review finding: {item}")
                recommendations.append(f"Resolve Senior Engineer feedback: {item}")

    if submission is not None and submission.extraction_status in ("extracted", "partial_extraction"):
        content_len = len(submission.extracted_content or submission.text_content or "")
        comm_score = 85 if (content_len >= 200 and review and review.verdict == "approved") else (70 if content_len >= 80 else 40)
        categories["communication"].update(
            score=comm_score,
            status="document_evidence",
            evidence=[str(submission.id)],
        )
        categories["workflow_discipline"].update(
            score=90 if submission.requirements_version >= 1 else 60,
            status="workflow_evidence",
            evidence=[str(submission.id)],
        )
        if categories["testing"]["score"] is None and "test_" in (submission.extracted_content or ""):
            categories["testing"].update(
                score=85 if (review and review.verdict == "approved") else 50,
                status="document_evidence",
                evidence=[str(submission.id)],
            )

    check = qa_result.get("interview") or {}
    if check.get("score") is not None:
        categories["understanding"] = {
            "weight": 25,
            "score": check["score"],
            "status": "qa_interview",
            "evidence": [str(test_run.id)],
        }
        if not check.get("passed"):
            recommendations.append(f"Revisit your own solution: {check.get('feedback', '')}")

    scored_weight = sum(c["weight"] for c in categories.values() if c["score"] is not None)
    weighted_sum = sum(c["weight"] * c["score"] for c in categories.values() if c["score"] is not None)
    aggregate = round(weighted_sum / scored_weight, 1) if scored_weight > 0 else None

    if not strengths and test_run and test_run.status == "passed":
        strengths.append("Submission satisfied QA acceptance criteria checks.")
    if not recommendations:
        if review and review.verdict == "approved":
            recommendations.append("Proceed to the next scenario to practice additional repository operations and edge cases.")
        else:
            recommendations.append("Revise the solution to satisfy all acceptance criteria and edge cases, then resubmit.")

    critical_gate = (
        test_run is not None
        and test_run.status == "passed"
        and review is not None
        and review.verdict == "approved"
    )

    return {
        "rubric_version": 1,
        "categories": categories,
        "aggregate": aggregate,
        "critical_gate_passed": critical_gate,
        "verification_mode": "executed_suite" if is_executed_suite else "direct_submission_evidence",
        "strengths": strengths,
        "weaknesses": weaknesses,
        "evidence_references": evidence_refs,
        "recommendations": recommendations,
    }


def recommend(scenarios, observed_skills, completed_ids):
    candidates = [
        s
        for s in scenarios
        if s.status == "available"
        and str(s.id) not in completed_ids
        and set(s.public_context.get("prerequisites", [])) <= set(observed_skills)
    ]
    return sorted(candidates, key=lambda s: (s.public_context.get("difficulty_rank", 1), str(s.id)))[:3]
