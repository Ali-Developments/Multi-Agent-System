# Evidence-Based Evaluation Service

[services/evaluation_service.py](file:///d:/Competitions/AOU/Multi-Agent-System/services/evaluation_service.py) computes developer assessments grounded in actual QA findings, Senior Engineer reviews, and submission artifacts.

## 1. Educational Rubric Weights (Rubric v1)

These weights represent our internal educational assessment rubric (not official hackathon judging criteria):

| Category | Weight | Evidence Source |
|---|---|---|
| **Functional correctness** | 35% | QA criteria verification (`test_runs.result.findings`) or executed test suite results |
| **Code quality** | 20% | Senior Engineer review verdict and code quality findings (`reviews`) |
| **Testing skills** | 15% | QA `test_plan_review` findings and submitted unit test coverage |
| **Problem solving** | 15% | Senior Engineer assessment of edge-case handling and algorithmic approach |
| **Communication** | 10% | Technical explanation clarity and structure in the submitted text or PDF |
| **Workflow discipline** | 5% | Requirement version alignment and iterative revision discipline |

## 2. Honest Evidence Distinction

- **Direct Submission Evidence (`verification_mode = "direct_submission_evidence"`)**:
  - When evaluating a text or PDF submission without container execution, `functional_correctness` is marked `status = "document_assessed_unexecuted"` based on the ratio of acceptance criteria verified as `met` or `partial` by the QA Agent.
  - It never claims `observed_suite_only` or `executed_test` unless the Docker sandbox runner actually executed a test suite.
- **Critical Completion Gate (`critical_gate_passed`)**:
  - High rubric scores in communication or workflow discipline cannot override a failed QA check or `changes_requested` Senior verdict.
  - `critical_gate_passed` is `True` only when `qa.status == "passed"`, `senior.verdict == "approved"`, `extraction_status != "insufficient_extraction"`, and the submission is the latest attempt for the current requirement version.

## 3. Assessment Outputs & Skill Profile Updates

Each persisted `Evaluation` (`evaluations.assessment`) includes:
- `categories`: Per-category weight, score, evidence status, and record UUID references.
- `aggregate`: Weighted average across categories with available evidence (or `null` if no evidence exists).
- `strengths`: Concrete verified strengths cited from QA and Senior findings.
- `weaknesses`: Specific unmet or partial criteria and Senior review findings.
- `recommendations`: Actionable improvement steps or next-scenario progression advice.
- `evidence_references`: Exact UUIDs of the evaluated `Submission`, `TestRun`, and `Review`.

When categories are scored, the orchestrator updates `skill_profiles` for the developer and `/users/me/recommendations` uses `recommend()` to suggest the next available scenario whose prerequisites are satisfied.
