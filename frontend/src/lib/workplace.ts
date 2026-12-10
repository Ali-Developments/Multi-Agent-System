import type { EvidenceType } from "../components/ui/Evidence";
import type { StageIndex } from "../components/ui/Pipeline";
import type { VerdictKind } from "../components/ui/Verdict";
import { MAX_PDF_SIZE_BYTES, MAX_TEXT_SUBMISSION_LENGTH } from "./api";
import type {
  AgentRole,
  QAFinding,
  QAReport,
  SeniorReview,
  SessionEventItem,
  SessionSummary,
  SubmissionItem,
  TaskItem,
} from "../types/api";

export interface RoleMeta {
  role: AgentRole;
  label: string;
  initial: string;
  boundary: string;
}

export const WORKPLACE_ROLES: RoleMeta[] = [
  {
    role: "client",
    label: "Client",
    initial: "C",
    boundary: "Clarifies requirements and business constraints. Does not read code or submissions.",
  },
  {
    role: "pm",
    label: "Project Manager",
    initial: "PM",
    boundary: "Tracks scope, task status, and review decisions. Cannot alter QA or Senior verdicts.",
  },
  {
    role: "senior",
    label: "Senior Engineer",
    initial: "SE",
    boundary: "Gives repository-aware hints and code review. Never writes the full solution for you.",
  },
  {
    role: "qa",
    label: "QA Engineer",
    initial: "QA",
    boundary: "Audits acceptance criteria with grounded evidence. Never fabricates unexecuted test runs.",
  },
];

export const WORKPLACE_PIPELINE_STAGES = [
  "Submit",
  "QA audit",
  "Senior review",
  "PM decision",
  "Done",
] as const;

export function roleMeta(role: AgentRole): RoleMeta {
  return WORKPLACE_ROLES.find((item) => item.role === role) ?? WORKPLACE_ROLES[0];
}

export function findSessionForTicket(sessions: SessionSummary[] | undefined, ticketId: string): SessionSummary | null {
  if (!sessions?.length) return null;
  const matching = sessions.filter((item) => item.scenario_id === ticketId);
  if (!matching.length) return null;
  const active = matching.find((item) => (item.latest_task_status || "").toLowerCase() !== "completed");
  return active ?? matching[0];
}

export function derivePipelineStage(
  task: TaskItem | null,
  latestSub: SubmissionItem | null,
  qaReport: QAReport | null,
  seniorReview: SeniorReview | null,
): StageIndex | 5 | null {
  if (!task) return null;
  const taskStatus = (task.status || "").toLowerCase();
  if (taskStatus === "completed" || taskStatus === "approved") return 5;
  if (!latestSub) return 0;
  if (!qaReport && (taskStatus === "submitted" || taskStatus === "resubmitted" || taskStatus === "under_review" || latestSub.status === "submitted")) {
    return 1;
  }
  if (qaReport && !seniorReview && taskStatus === "under_review") {
    return 2;
  }
  if (taskStatus === "changes_requested" || taskStatus === "revision" || taskStatus === "blocked") {
    return 3;
  }
  if (qaReport && seniorReview) {
    return 3;
  }
  return 0;
}

export function qaStatusToVerdict(status: QAFinding["status"] | string): VerdictKind {
  switch (status) {
    case "met":
    case "passed":
    case "approved":
      return "pass";
    case "partial":
    case "changes_requested":
    case "mentoring":
      return "changes";
    case "not_met":
    case "failed":
    case "infrastructure_error":
    case "insufficient_evidence":
      return "fail";
    default:
      return "pending";
  }
}

export function formatEvidenceKind(kind: string): EvidenceType {
  switch (kind) {
    case "executed_test":
      return "Executed test";
    case "static_analysis":
    case "file":
    case "diff":
      return "Static analysis";
    default:
      return "Document evidence";
  }
}

export function formatLabel(value: string): string {
  return value.replace(/_/g, " ");
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function validateTextSubmission(text: string): string | null {
  const cleaned = text.replace(/\0/g, "").trim();
  if (!cleaned) {
    return "Enter your solution code or explanation before submitting.";
  }
  if (cleaned.length > MAX_TEXT_SUBMISSION_LENGTH) {
    return `Text submission exceeds the ${MAX_TEXT_SUBMISSION_LENGTH.toLocaleString()} character limit.`;
  }
  return null;
}

export function validatePdfFile(file: File | null): string | null {
  if (!file) {
    return "Choose a PDF file to upload.";
  }
  const hasPdfExt = file.name.toLowerCase().endsWith(".pdf");
  const validMime =
    !file.type ||
    file.type === "application/pdf" ||
    file.type === "application/x-pdf" ||
    file.type === "application/octet-stream";
  if (!hasPdfExt || !validMime) {
    return "Only .pdf files are supported for document submissions.";
  }
  if (file.size <= 0) {
    return "The selected PDF file is empty.";
  }
  if (file.size > MAX_PDF_SIZE_BYTES) {
    return `PDF file exceeds the ${formatBytes(MAX_PDF_SIZE_BYTES)} maximum upload size.`;
  }
  return null;
}

export function latestOnboardingEvent(events: SessionEventItem[] | undefined): SessionEventItem | null {
  if (!events?.length) return null;
  const onboarding = events.filter((ev) => ev.kind === "onboarding");
  return onboarding.length ? onboarding[onboarding.length - 1] : null;
}

export function latestSubmissionEvent(
  events: SessionEventItem[] | undefined,
  submissionId: string | null,
): SessionEventItem | null {
  if (!events?.length || !submissionId) return null;
  const matches = events.filter(
    (ev) => ev.kind === "submission" && ev.payload?.submission_id === submissionId,
  );
  return matches.length ? matches[matches.length - 1] : null;
}
