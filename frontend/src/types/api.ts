export type AgentRole = "client" | "pm" | "senior" | "qa";

export interface CompanyInfo {
  id: string;
  name: string;
  policies: {
    engineering_standards?: string[];
    submission_policy?: string;
    review_gate?: string;
  };
}

export interface UserProfile {
  id: string;
  name: string;
  github_login: string | null;
  preferences: {
    experience_level?: string;
    focus_area?: string;
    preferred_language?: string;
  };
  company?: CompanyInfo | null;
}

export interface ProjectManifest {
  id: string;
  project_id: string;
  name: string;
  repository: string;
  source_url: string;
  base_commit_sha: string;
  license: string;
  description: string;
  languages: string[];
  frameworks: string[];
  difficulty: string;
  documentation_paths: string[];
  test_paths: string[];
  baseline_validation_status: string;
  imported_at: string;
  provenance: string;
  baseline_result?: {
    status: string;
    counts?: {
      tests: number;
      failures: number;
      errors: number;
      skipped: number;
    };
    duration_seconds?: number;
  };
}

export interface ScenarioContext {
  scenario_id: string;
  project_id: string;
  base_commit_sha: string;
  scenario_version: number;
  source_provenance?: {
    kind: string;
    source_url: string;
  };
  business_context: string;
  task_title: string;
  task_category: string;
  difficulty: string;
  difficulty_rank: number;
  expected_skills: string[];
  learning_objectives: string[];
  client_requirements: string[];
  acceptance_criteria: string[];
  estimated_minutes: number;
  public_test_references: string[];
  mentoring_policy: string;
  suite: string;
}

export interface ScenarioItem {
  id: string;
  project_id: string;
  title: string;
  context: ScenarioContext;
}

export interface SessionSummary {
  id: string;
  project_id: string;
  project_name: string;
  repository: string;
  base_sha: string | null;
  scenario_id: string;
  scenario_title: string;
  status: string;
  created_at: string;
  task_count: number;
  latest_task_status: string;
}

export interface TaskItem {
  id: string;
  title: string;
  priority: "low" | "normal" | "high" | string;
  status: string;
  revision_count: number;
  latest_submission_id: string | null;
}

export interface RequirementItem {
  id: string;
  version: number;
  content: {
    requirements: string[];
    acceptance_criteria: string[];
  };
}

export interface SessionDetail {
  id: string;
  user_id: string;
  project_id: string;
  scenario_id: string;
  working_repository: string | null;
  status: string;
  created_at: string;
  company: CompanyInfo | null;
  project: ProjectManifest | null;
  scenario: {
    id: string;
    title: string;
    status: string;
    context: ScenarioContext;
  } | null;
  requirements: RequirementItem[];
  tasks: TaskItem[];
}

export interface EvidenceRef {
  kind: "scenario" | "requirement" | "file" | "diff" | "submission" | "test_run" | "review";
  reference: string;
  commit_sha: string | null;
}

export interface QAFinding {
  criterion: string;
  status: "met" | "not_met" | "partial" | "unverified";
  evaluation_method:
    | "document_review"
    | "requirements_validation"
    | "static_code_review"
    | "test_plan_review"
    | "automated_execution";
  evidence_type:
    | "executed_test"
    | "static_analysis"
    | "document_evidence"
    | "llm_assessment"
    | "user_reported"
    | "insufficient_evidence"
    | "not_verified";
  detail: string;
}

export interface AgentResult {
  request_id: string;
  agent_role: AgentRole;
  status: "success" | "error";
  reply: string;
  structured_data: Record<string, unknown>;
  proposed_events: Array<{ type: string; data: Record<string, unknown> }>;
  evidence_references: EvidenceRef[];
  error: string | null;
}

export interface ChatMessageItem {
  id: string;
  session_id: string;
  request_id: string;
  conversation_id: string;
  agent_role: AgentRole;
  sender: "user" | "assistant";
  channel: "text" | "voice" | "system";
  content: string;
  delivery_status: string;
  created_at: string;
  evidence_references?: EvidenceRef[];
}

export interface PageExtractionMeta {
  page_number: number;
  char_count: number;
  word_count: number;
  image_count: number;
  has_extractable_text: boolean;
  status: string;
}

export interface SubmissionItem {
  id: string;
  user_id: string | null;
  session_id: string | null;
  task_id: string;
  submission_type: "TEXT" | "PDF" | "GITHUB_PR";
  text_content: string | null;
  file_path: string | null;
  extracted_content: string | null;
  extraction_status: "extracted" | "partial_extraction" | "insufficient_extraction" | string;
  extraction_metadata: {
    source?: string;
    total_characters?: number;
    line_count?: number;
    page_count?: number;
    total_images?: number;
    has_unverified_visuals?: boolean;
    filename?: string;
    file_size_bytes?: number;
    sha256?: string;
    parser?: string;
    pages?: PageExtractionMeta[];
  };
  requirements_version: number;
  attempt_number: number;
  status: string;
  submitted_at: string;
  reviewed_at: string | null;
  head_sha: string | null;
}

export interface QAReport {
  id: string;
  submission_id: string;
  attempt_number: number;
  requirements_version: number;
  head_sha: string | null;
  status: "passed" | "failed" | "infrastructure_error" | string;
  verdict: string;
  evaluation_methods: string[];
  findings: QAFinding[];
  explanation: string | null;
  counts?: {
    criteria_total?: number;
    met?: number;
    partial?: number;
    not_met?: number;
    unverified?: number;
    tests?: number;
    failures?: number;
    errors?: number;
    skipped?: number;
  };
  duration_seconds?: number;
}

export interface SeniorReview {
  id: string;
  submission_id: string;
  attempt_number: number;
  requirement_version: number;
  head_sha: string | null;
  verdict: "approved" | "changes_requested" | "mentoring" | string;
  findings: {
    reply?: string;
    verdict?: string;
    findings?: string[];
    evidence?: EvidenceRef[];
    evidence_references?: EvidenceRef[];
  };
}

export interface RubricCategoryScore {
  weight: number;
  score: number | null;
  status: string;
  evidence: string[];
}

export interface TaskEvaluation {
  status?: string;
  rubric_version?: number;
  categories?: Record<string, RubricCategoryScore>;
  aggregate?: number | null;
  critical_gate_passed?: boolean;
  verification_mode?: string;
  strengths?: string[];
  weaknesses?: string[];
  evidence_references?: Array<{
    kind: string;
    id: string;
    type?: string;
    attempt?: number;
    status?: string;
    verdict?: string;
  }>;
  recommendations?: string[];
  evaluated_attempt_number?: number;
  evaluated_requirements_version?: number;
}

export interface UserEvaluationHistoryItem {
  id: string;
  task_id: string;
  task_title: string;
  task_status: string;
  session_id: string;
  scenario_title: string;
  submission_id: string;
  submission_type: string;
  attempt_number: number;
  created_at: string;
  assessment: TaskEvaluation;
}

export interface SkillProfileItem {
  skill: string;
  evidence: {
    evaluation_id?: string;
    submission_id?: string;
    test_run_id?: string;
    review_id?: string;
    score?: number;
    status?: string;
    confidence?: string;
  };
}

export interface SessionEventItem {
  id: string;
  kind: string;
  status: string;
  error: string | null;
  attempts: number;
  payload: Record<string, unknown>;
  result: Record<string, unknown> | null;
}

export interface VoiceTokenResponse {
  token: string;
  url: string;
  room: string;
  role: AgentRole;
  conversation_id: string;
  role_selection: string;
}


export interface Interview {
  /** Answers already given on a voice call. */
  spoken_answers?: string[];
  questions: string[];
  passed: boolean | null;
  score: number | null;
  feedback: string | null;
  discussion: "open" | "done" | null;
}
