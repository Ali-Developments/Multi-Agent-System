import type {
  AgentResult,
  AgentRole,
  Interview,
  ChatMessageItem,
  ProjectManifest,
  QAReport,
  ScenarioItem,
  SeniorReview,
  SessionDetail,
  SessionEventItem,
  SessionSummary,
  SkillProfileItem,
  SubmissionItem,
  TaskEvaluation,
  TaskItem,
  UserEvaluationHistoryItem,
  UserProfile,
  VoiceTokenResponse,
} from "../types/api";
import type { Ticket, TicketSetup } from "../types/tickets";

const STORAGE_TOKEN_KEY = "nile_workplace_bearer_token_v1";
const STORAGE_SESSION_KEY = "nile_workplace_active_session_v1";

export const MAX_TEXT_SUBMISSION_LENGTH = 200_000;
export const MAX_PDF_SIZE_BYTES = 10_485_760;

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

/** A full-page navigation, not a fetch: the browser leaves for GitHub and comes back signed in. */
export const GITHUB_SIGN_IN_URL = `${API_BASE}/auth/github/login`;

const unauthorizedListeners = new Set<() => void>();

export function subscribeUnauthorized(listener: () => void): () => void {
  unauthorizedListeners.add(listener);
  return () => unauthorizedListeners.delete(listener);
}

function notifyUnauthorized(): void {
  setStoredToken("");
  for (const listener of unauthorizedListeners) {
    listener();
  }
}

export function getStoredToken(): string {
  try {
    return localStorage.getItem(STORAGE_TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setStoredToken(token: string): void {
  try {
    if (token) {
      localStorage.setItem(STORAGE_TOKEN_KEY, token.trim());
    } else {
      localStorage.removeItem(STORAGE_TOKEN_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

export function getStoredSessionId(): string {
  try {
    return localStorage.getItem(STORAGE_SESSION_KEY) || "";
  } catch {
    return "";
  }
}

export function setStoredSessionId(sessionId: string): void {
  try {
    if (sessionId) {
      localStorage.setItem(STORAGE_SESSION_KEY, sessionId);
    } else {
      localStorage.removeItem(STORAGE_SESSION_KEY);
    }
  } catch {
    // ignore
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
  tokenOverride?: string
): Promise<T> {
  const token = tokenOverride !== undefined ? tokenOverride : getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      if (payload && typeof payload.detail === "string") {
        detail = payload.detail;
      }
    } catch {
      // ignore
    }
    if (response.status === 401 && token) {
      notifyUnauthorized();
    }
    throw new ApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => requestJson<{ status: string; agents: AgentRole[] }>("/health", {}, ""),
  ready: () => requestJson<{ database: string }>("/ready", {}, ""),

  registerUser: (input: {
    name: string;
    github_login?: string | null;
    preferences?: Record<string, unknown>;
  }) =>
    requestJson<UserProfile & { token: string }>(
      "/auth/register",
      {
        method: "POST",
        body: JSON.stringify(input),
      },
      ""
    ),

  getMe: (tokenOverride?: string) =>
    requestJson<UserProfile>("/users/me", {}, tokenOverride),

  updateMe: (input: {
    name?: string;
    github_login?: string | null;
    preferences?: Record<string, unknown>;
  }) =>
    requestJson<UserProfile>("/users/me", {
      method: "PATCH",
      body: JSON.stringify(input),
    }),

  githubSignInStatus: () =>
    requestJson<{ sign_in_available: boolean }>("/auth/github/status", {}, ""),

  listTickets: () => requestJson<Ticket[]>("/tickets"),
  getTicketSetup: (ticketId: string) => requestJson<TicketSetup>(`/tickets/${ticketId}/setup`),
  startTicketSetup: (ticketId: string) =>
    requestJson<TicketSetup>(`/tickets/${ticketId}/setup`, { method: "POST" }),

  listProjects: () => requestJson<ProjectManifest[]>("/projects"),
  getProject: (projectId: string) => requestJson<ProjectManifest>(`/projects/${projectId}`),
  listScenarios: () => requestJson<ScenarioItem[]>("/scenarios"),

  listSessions: () => requestJson<SessionSummary[]>("/sessions"),
  getSessionDetail: (sessionId: string) =>
    requestJson<SessionDetail>(`/sessions/${sessionId}`),

  createSession: (scenarioId: string, workingRepository?: string | null) =>
    requestJson<{
      id: string;
      project_id: string;
      scenario_id: string;
      status: string;
    }>("/sessions", {
      method: "POST",
      body: JSON.stringify({
        scenario_id: scenarioId,
        working_repository: workingRepository || null,
      }),
    }),

  onboardSession: (sessionId: string) =>
    requestJson<{
      session_id: string;
      status: string;
      task_id: string | null;
      task_title: string | null;
      pm_reply?: string;
    }>(`/sessions/${sessionId}/onboard`, {
      method: "POST",
    }),

  listSessionTasks: (sessionId: string) =>
    requestJson<TaskItem[]>(`/sessions/${sessionId}/tasks`),

  listSessionEvents: (sessionId: string) =>
    requestJson<SessionEventItem[]>(`/sessions/${sessionId}/events`),

  listSessionMessages: (sessionId: string, role?: AgentRole) => {
    const query = role ? `?role=${encodeURIComponent(role)}` : "";
    return requestJson<ChatMessageItem[]>(`/sessions/${sessionId}/messages${query}`);
  },

  chatWithAgent: (
    role: AgentRole,
    input: {
      request_id?: string;
      session_id: string;
      conversation_id: string;
      task_id?: string | null;
      message: string;
      channel?: "text" | "voice";
    }
  ) =>
    requestJson<AgentResult>(`/agents/${role}/chat`, {
      method: "POST",
      body: JSON.stringify(input),
    }),

  streamAgentMessage: async (
    role: AgentRole,
    input: {
      request_id?: string;
      session_id: string;
      conversation_id: string;
      task_id?: string | null;
      message: string;
      channel?: "text" | "voice";
    },
    callbacks: {
      onDelta: (delta: string) => void;
      onFinal: (result: AgentResult) => void;
      onError: (errCode: string) => void;
    },
    signal?: AbortSignal
  ): Promise<void> => {
    const token = getStoredToken();
    const response = await fetch(`${API_BASE}/agents/${role}/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(input),
      signal,
    });

    if (!response.ok || !response.body) {
      let detail = `Streaming request failed (${response.status})`;
      try {
        const errPayload = await response.json();
        if (errPayload?.detail) detail = errPayload.detail;
      } catch {
        // ignore
      }
      if (response.status === 401 && token) {
        notifyUnauthorized();
      }
      throw new ApiError(response.status, detail);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let terminal = false;

    const processLine = (rawLine: string) => {
      const line = rawLine.trim();
      if (!line.startsWith("data: ")) return;
      const jsonStr = line.slice(6);
      const event = JSON.parse(jsonStr) as {
        type: "text_delta" | "final" | "error" | "status";
        text?: string;
        result?: AgentResult;
        error?: string;
      };
      if (event.type === "text_delta" && event.text) {
        callbacks.onDelta(event.text);
      } else if (event.type === "final" && event.result) {
        terminal = true;
        callbacks.onFinal(event.result);
      } else if (event.type === "error") {
        terminal = true;
        callbacks.onError(event.error || "agent_execution_failed");
      }
    };

    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";
        for (const rawLine of lines) {
          processLine(rawLine);
        }
      }
      buffer += decoder.decode();
      if (buffer.trim()) {
        for (const rawLine of buffer.split("\n")) {
          processLine(rawLine);
        }
      }
      if (!terminal) {
        throw new Error("Connection ended before the response was complete. Please check history before retrying.");
      }
    } finally {
      await reader.cancel().catch(() => {});
      reader.releaseLock();
    }
  },

  submitTextSolution: (taskId: string, textContent: string) =>
    requestJson<SubmissionItem>(`/tasks/${taskId}/submissions/text`, {
      method: "POST",
      body: JSON.stringify({ text_content: textContent }),
    }),

  submitPdfSolution: (
    taskId: string,
    file: File,
    onProgress?: (percent: number) => void
  ): Promise<SubmissionItem> => {
    return new Promise((resolve, reject) => {
      const token = getStoredToken();
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/tasks/${taskId}/submissions/pdf`);
      if (token) {
        xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      }
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && onProgress) {
          onProgress(Math.round((event.loaded / event.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText) as SubmissionItem);
          } catch (err) {
            reject(err);
          }
        } else {
          let detail = `PDF upload failed (${xhr.status})`;
          try {
            const parsed = JSON.parse(xhr.responseText);
            if (parsed?.detail) detail = parsed.detail;
          } catch {
            // ignore
          }
          if (xhr.status === 401 && token) {
            notifyUnauthorized();
          }
          reject(new ApiError(xhr.status, detail));
        }
      };
      xhr.timeout = 120000;
      xhr.ontimeout = () => reject(new ApiError(0, "PDF upload timed out. Check submission history before retrying."));
      xhr.onerror = () => reject(new ApiError(0, "Network error during PDF upload"));
      const formData = new FormData();
      formData.append("file", file);
      xhr.send(formData);
    });
  },

  processSubmission: (submissionId: string) =>
    requestJson<{
      submission_id: string;
      submission_status: string;
      task_status: string;
      workflow_outcome: {
        qa_status?: string;
        verdict?: string;
        next_action?: string;
      };
    }>(`/submissions/${submissionId}/process`, {
      method: "POST",
    }),

  getSubmission: (submissionId: string) =>
    requestJson<SubmissionItem>(`/submissions/${submissionId}`),

  listTaskSubmissions: (taskId: string) =>
    requestJson<SubmissionItem[]>(`/tasks/${taskId}/submissions`),

  getInterview: (submissionId: string) => requestJson<Interview>(`/submissions/${submissionId}/interview`),
  answerInterview: (submissionId: string, answers: string[]) =>
    requestJson<{ passed: boolean }>(`/submissions/${submissionId}/interview/answers`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    }),
  finishDiscussion: (submissionId: string) =>
    requestJson<{ discussion: string }>(`/submissions/${submissionId}/discussion/finish`, { method: "POST" }),

  getSubmissionQA: (submissionId: string) =>
    requestJson<QAReport>(`/submissions/${submissionId}/qa`),

  getSubmissionReview: (submissionId: string) =>
    requestJson<SeniorReview>(`/submissions/${submissionId}/review`),

  getTaskEvaluation: (taskId: string) =>
    requestJson<TaskEvaluation>(`/tasks/${taskId}/evaluation`),

  listMySkills: () => requestJson<SkillProfileItem[]>("/users/me/skills"),
  listMyEvaluations: () =>
    requestJson<UserEvaluationHistoryItem[]>("/users/me/evaluations"),
  getRecommendations: () =>
    requestJson<{ rule: string; scenario_ids: string[] }>("/users/me/recommendations"),

  createVoiceToken: (sessionId: string, role: AgentRole = "senior") =>
    requestJson<VoiceTokenResponse>("/voice/token", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId, role }),
    }),

  reportVoiceDelivery: (
    requestId: string,
    status: "interrupted" | "playout_observed"
  ) =>
    requestJson<{ status: string }>(`/messages/${requestId}/delivery`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),
};

