import type { AgentRole } from "../types/api";

export interface AgentIdentity {
  role: AgentRole;
  name: string;
  arabicTitle: string;
  jobTitle: string;
  handle: string;
  department: string;
  owner: string;
  accentHex: string;
  badgeBg: string;
  badgeText: string;
  badgeBorder: string;
  ringClass: string;
  dotClass: string;
  tagline: string;
  capabilities: string[];
  quickPrompts: string[];
}

export const AGENT_ROLES: AgentRole[] = ["client", "pm", "senior", "qa"];

export const AGENT_DIRECTORY: Record<AgentRole, AgentIdentity> = {
  client: {
    role: "client",
    name: "Mohamed Mahmoud",
    arabicTitle: "العميل ومالك المنتج",
    jobTitle: "Product Stakeholder & Client Representative",
    handle: "@client.stakeholder",
    department: "Business & Domain Strategy",
    owner: "Mohamed Mahmoud",
    accentHex: "#F59E0B",
    badgeBg: "bg-amber-500/10",
    badgeText: "text-amber-400",
    badgeBorder: "border-amber-500/30",
    ringClass: "focus-visible:ring-amber-400",
    dotClass: "bg-amber-400",
    tagline:
      "Defines business objectives, domain constraints, and acceptance expectations grounded in the active scenario.",
    capabilities: ["Scenario Context", "Requirement Clarifications", "Scope Boundaries"],
    quickPrompts: [
      "Can you clarify the business objective and edge-case expectations for this requirement?",
      "What should happen if the target document field already exists with None or False?",
      "Are there any backward-compatibility constraints I must preserve for existing callers?",
    ],
  },
  pm: {
    role: "pm",
    name: "Salma",
    arabicTitle: "مديرة المشروع التقني",
    jobTitle: "Engineering Project Manager",
    handle: "@salma.pm",
    department: "Delivery & Lifecycle Governance",
    owner: "Salma",
    accentHex: "#38BDF8",
    badgeBg: "bg-sky-500/10",
    badgeText: "text-sky-400",
    badgeBorder: "border-sky-500/30",
    ringClass: "focus-visible:ring-sky-400",
    dotClass: "bg-sky-400",
    tagline:
      "Converts approved requirements into engineering tasks, tracks revisions, and enforces the deterministic completion gate.",
    capabilities: ["Task Breakdown", "Priority & Status Tracking", "QA & Senior Synthesis"],
    quickPrompts: [
      "What are the exact acceptance criteria and priority for my current assigned task?",
      "Can you summarize the latest QA and Senior Engineer review status on my submission?",
      "What do I need to resolve before this task can transition to completed?",
    ],
  },
  senior: {
    role: "senior",
    name: "Ali",
    arabicTitle: "كبير مهندسي البرمجيات",
    jobTitle: "Principal / Senior Software Engineer",
    handle: "@ali.senior",
    department: "Architecture, Code Review & Voice Mentoring",
    owner: "Ali",
    accentHex: "#22C55E",
    badgeBg: "bg-emerald-500/10",
    badgeText: "text-emerald-400",
    badgeBorder: "border-emerald-500/30",
    ringClass: "focus-visible:ring-emerald-400",
    dotClass: "bg-emerald-400",
    tagline:
      "Provides repository-aware mentoring, progressive code hints, architecture guidance, and line/page-cited solution reviews.",
    capabilities: [
      "Pinned Repository File Reader",
      "Progressive Mentoring Hints",
      "Code & PDF Page Review",
      "Egyptian Arabic Voice Room",
    ],
    quickPrompts: [
      "Can you inspect tinydb/operations.py and explain how existing update closures are structured?",
      "Give me a progressive hint on handling falsy values like None or False without solving the task for me.",
      "What unit test patterns are used in tests/test_operations.py for update helpers?",
    ],
  },
  qa: {
    role: "qa",
    name: "Ziad",
    arabicTitle: "مهندس ضمان الجودة والاختبارات",
    jobTitle: "Lead QA & Verification Engineer",
    handle: "@ziad.qa",
    department: "Quality Assurance & Evidence Verification",
    owner: "Ziad",
    accentHex: "#F43F5E",
    badgeBg: "bg-rose-500/10",
    badgeText: "text-rose-400",
    badgeBorder: "border-rose-500/30",
    ringClass: "focus-visible:ring-rose-400",
    dotClass: "bg-rose-400",
    tagline:
      "Audits submitted code and PDF documents against acceptance criteria, classifying every finding by evaluation method and evidence type.",
    capabilities: [
      "Static Code & Test Plan Review",
      "Acceptance Criteria Audit",
      "Evidence Type Classification",
      "Sandbox Suite Verification",
    ],
    quickPrompts: [
      "How will my text or PDF submission be evaluated against the scenario acceptance criteria?",
      "Which edge cases should my pytest unit test plan cover to pass QA verification?",
      "Can you explain the evidence types and findings from my latest QA report?",
    ],
  },
};

export const TASK_STATUS_META: Record<
  string,
  { label: string; colorClass: string; borderClass: string; bgClass: string; stepIndex: number }
> = {
  onboarding_pending: {
    label: "Onboarding Pending",
    colorClass: "text-slate-300",
    borderClass: "border-slate-700",
    bgClass: "bg-slate-800/60",
    stepIndex: 0,
  },
  assigned: {
    label: "Assigned",
    colorClass: "text-sky-400",
    borderClass: "border-sky-500/30",
    bgClass: "bg-sky-500/10",
    stepIndex: 1,
  },
  in_progress: {
    label: "In Progress",
    colorClass: "text-sky-300",
    borderClass: "border-sky-500/30",
    bgClass: "bg-sky-500/10",
    stepIndex: 1,
  },
  submitted: {
    label: "Submitted",
    colorClass: "text-amber-400",
    borderClass: "border-amber-500/30",
    bgClass: "bg-amber-500/10",
    stepIndex: 2,
  },
  resubmitted: {
    label: "Resubmitted",
    colorClass: "text-amber-400",
    borderClass: "border-amber-500/30",
    bgClass: "bg-amber-500/10",
    stepIndex: 2,
  },
  under_review: {
    label: "Under Review",
    colorClass: "text-purple-300",
    borderClass: "border-purple-500/30",
    bgClass: "bg-purple-500/10",
    stepIndex: 3,
  },
  reviewing: {
    label: "Reviewing",
    colorClass: "text-purple-300",
    borderClass: "border-purple-500/30",
    bgClass: "bg-purple-500/10",
    stepIndex: 3,
  },
  changes_requested: {
    label: "Changes Requested",
    colorClass: "text-rose-400",
    borderClass: "border-rose-500/30",
    bgClass: "bg-rose-500/10",
    stepIndex: 3,
  },
  revision: {
    label: "Revision Requested",
    colorClass: "text-rose-400",
    borderClass: "border-rose-500/30",
    bgClass: "bg-rose-500/10",
    stepIndex: 3,
  },
  approved: {
    label: "Approved",
    colorClass: "text-emerald-400",
    borderClass: "border-emerald-500/30",
    bgClass: "bg-emerald-500/10",
    stepIndex: 4,
  },
  completed: {
    label: "Completed",
    colorClass: "text-emerald-400",
    borderClass: "border-emerald-500/30",
    bgClass: "bg-emerald-500/15",
    stepIndex: 5,
  },
  blocked: {
    label: "Blocked (Infra)",
    colorClass: "text-orange-400",
    borderClass: "border-orange-500/30",
    bgClass: "bg-orange-500/10",
    stepIndex: 3,
  },
};

export function getTaskStatusMeta(status: string | undefined) {
  const key = (status || "assigned").toLowerCase();
  return (
    TASK_STATUS_META[key] || {
      label: status || "Assigned",
      colorClass: "text-slate-300",
      borderClass: "border-slate-700",
      bgClass: "bg-slate-800/60",
      stepIndex: 1,
    }
  );
}

