import type {
  QAReport,
  SeniorReview,
  SubmissionItem,
  TaskEvaluation,
  TaskItem,
} from "../../types/api";
import {
  CheckCircle2,
  AlertTriangle,
  Clock,
  FileCode2,
  ShieldCheck,
  Terminal,
  Kanban,
  Award,
  Loader2,
} from "lucide-react";

interface WorkflowPipelineProps {
  task: TaskItem | null;
  latestSubmission: SubmissionItem | null;
  qaReport: QAReport | null;
  seniorReview: SeniorReview | null;
  evaluation: TaskEvaluation | null;
  isProcessing?: boolean;
}

export function WorkflowPipeline({
  task,
  latestSubmission,
  qaReport,
  seniorReview,
  evaluation,
  isProcessing = false,
}: WorkflowPipelineProps) {
  const hasSubmission = Boolean(latestSubmission);
  const qaDone = Boolean(qaReport);
  const qaPassed = qaReport?.status === "passed";
  const seniorDone = Boolean(seniorReview);
  const seniorApproved = seniorReview?.verdict === "approved";
  const taskStatus = (task?.status || "assigned").toLowerCase();
  const pmDecided =
    taskStatus === "completed" ||
    taskStatus === "changes_requested" ||
    taskStatus === "revision" ||
    taskStatus === "blocked";
  const evalReady =
    Boolean(evaluation) &&
    evaluation?.status !== "insufficient_evidence" &&
    Boolean(evaluation?.categories);

  const stages = [
    {
      id: "submission",
      title: "1. Submission",
      actor: latestSubmission ? `${latestSubmission.submission_type} #${latestSubmission.attempt_number}` : "Developer",
      icon: FileCode2,
      state: hasSubmission
        ? latestSubmission?.extraction_status === "insufficient_extraction"
          ? "failed"
          : "passed"
        : "pending",
      detail: latestSubmission
        ? `${latestSubmission.extraction_status.replace(/_/g, " ")} · v${latestSubmission.requirements_version}`
        : "Awaiting Text or PDF solution",
    },
    {
      id: "qa",
      title: "2. QA Audit",
      actor: "Ziad (@ziad.qa)",
      icon: ShieldCheck,
      state: isProcessing && !qaDone
        ? "active"
        : qaDone
        ? qaPassed
          ? "passed"
          : "failed"
        : "pending",
      detail: qaReport
        ? `${qaReport.status.toUpperCase()} · ${qaReport.findings?.length || 0} criteria checked`
        : isProcessing
        ? "Auditing acceptance criteria…"
        : "Waiting for submission",
    },
    {
      id: "senior",
      title: "3. Senior Review",
      actor: "Ali (@ali.senior)",
      icon: Terminal,
      state:
        isProcessing && qaDone && !seniorDone
          ? "active"
          : seniorDone
          ? seniorApproved
            ? "passed"
            : "failed"
          : "pending",
      detail: seniorReview
        ? `Verdict: ${seniorReview.verdict.replace(/_/g, " ")}`
        : isProcessing
        ? "Inspecting code & PDF pages…"
        : "Waiting for QA audit",
    },
    {
      id: "pm",
      title: "4. PM Gate",
      actor: "Salma (@salma.pm)",
      icon: Kanban,
      state: isProcessing
        ? "active"
        : !hasSubmission
        ? "pending"
        : taskStatus === "completed"
        ? "passed"
        : pmDecided
        ? "failed"
        : "pending",
      detail:
        taskStatus === "completed"
          ? "Approved & Completed"
          : taskStatus === "changes_requested" || taskStatus === "revision"
          ? `Revision #${task?.revision_count || 1} requested`
          : "Deterministic policy gate",
    },
    {
      id: "evaluation",
      title: "5. Evaluation",
      actor: "Rubric Engine v1",
      icon: Award,
      state: evalReady
        ? evaluation?.critical_gate_passed
          ? "passed"
          : "failed"
        : isProcessing
        ? "active"
        : "pending",
      detail: evalReady
        ? `Aggregate: ${evaluation?.aggregate ?? "N/A"}% · ${
            evaluation?.critical_gate_passed ? "Gate Passed" : "Gate Unmet"
          }`
        : "6-category evidence rubric",
    },
  ];

  return (
    <section
      aria-label="Multi-agent review pipeline"
      className="rounded-xl border border-[#1E293B] bg-[#0F141C] p-4"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs font-semibold tracking-tight text-slate-200">
            LangGraph Verification Pipeline
          </span>
          <span className="rounded border border-slate-700/80 bg-slate-800/60 px-2 py-0.5 font-mono text-[11px] text-slate-300">
            submission_graph
          </span>
        </div>
        {latestSubmission ? (
          <span className="font-mono text-xs text-slate-400 tabular-nums">
            Attempt #{latestSubmission.attempt_number} · Req v{latestSubmission.requirements_version}
          </span>
        ) : null}
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
        {stages.map((stage) => {
          const Icon = stage.icon;
          const isPassed = stage.state === "passed";
          const isFailed = stage.state === "failed";
          const isActive = stage.state === "active";

          const cardStyle = isPassed
            ? "border-emerald-500/35 bg-emerald-500/[0.06]"
            : isFailed
            ? "border-rose-500/35 bg-rose-500/[0.06]"
            : isActive
            ? "border-sky-400/50 bg-sky-500/[0.08]"
            : "border-[#1E293B] bg-[#0A0D12]/70";

          return (
            <div
              key={stage.id}
              className={`flex flex-col justify-between rounded-lg border p-3 transition-colors duration-150 ${cardStyle}`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      isPassed
                        ? "text-emerald-400"
                        : isFailed
                        ? "text-rose-400"
                        : isActive
                        ? "text-sky-400"
                        : "text-slate-500"
                    }`}
                    aria-hidden="true"
                  />
                  <span className="truncate font-mono text-xs font-semibold text-slate-100">
                    {stage.title}
                  </span>
                </div>
                {isActive ? (
                  <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-sky-400" aria-label="Running" />
                ) : isPassed ? (
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" aria-label="Passed" />
                ) : isFailed ? (
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-rose-400" aria-label="Attention required" />
                ) : (
                  <Clock className="h-3.5 w-3.5 shrink-0 text-slate-600" aria-label="Pending" />
                )}
              </div>

              <div className="mt-2">
                <p className="truncate text-[11px] font-medium text-slate-300">{stage.actor}</p>
                <p className="mt-0.5 truncate font-mono text-[11px] text-slate-400">{stage.detail}</p>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

