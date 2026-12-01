export type TicketStatus =
  | "not_started"
  | "setting_up"
  | "setup_failed"
  | "ready"
  | "in_progress"
  | "completed";

export interface Ticket {
  id: string;
  /** Jira-style issue key, e.g. "TINY-1". Null until the scenario file sets one. */
  key: string | null;
  title: string;
  project: { id: string; name: string; repository: string };
  difficulty: string | null;
  category: string | null;
  estimated_minutes: number | null;
  skills: string[];
  business_context: string | null;
  status: TicketStatus;
}

export interface LearnerRepositoryView {
  status: "creating" | "ready" | "failed";
  full_name: string | null;
  html_url: string | null;
  clone_url: string | null;
  codespaces_url: string | null;
  invitation_url: string | null;
  error: string | null;
}

export interface TicketSetup {
  ticket: Ticket;
  github: { linked: boolean; login: string | null };
  repository_creation: "available" | "not_configured" | "no_template";
  repository: LearnerRepositoryView | null;
  collaborator: "accepted" | "pending" | "unknown" | null;
}
