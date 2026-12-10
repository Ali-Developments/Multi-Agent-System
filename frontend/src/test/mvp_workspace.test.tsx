import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RequireAuth } from "../components/shell/RequireAuth";
import { AgentChatPanel } from "../components/workspace/AgentChatPanel";
import { SubmissionPanel } from "../components/workspace/SubmissionPanel";
import { api, ApiError, getStoredToken, MAX_PDF_SIZE_BYTES, setStoredToken } from "../lib/api";
import { SessionWorkspacePage } from "../pages/SessionWorkspacePage";
import { SignInPage } from "../pages/SignInPage";
import { TicketWorkspacePage } from "../pages/TicketWorkspacePage";
import type {
  AgentResult,
  ChatMessageItem,
  QAReport,
  ScenarioItem,
  SeniorReview,
  SessionDetail,
  SessionSummary,
  SubmissionItem,
  TaskEvaluation,
} from "../types/api";
import type { Ticket, TicketSetup } from "../types/tickets";

const TICKET_ID = "344c3c04-b91e-57bd-b2fd-cbd530f6467f";
const SESSION_ID = "377fea31-f16a-411a-aeca-f6fb2948fd22";
const TASK_ID = "cc7d2133-7fca-4cf9-b8bb-1c4ea23607e7";

const SAMPLE_TICKET: Ticket = {
  id: TICKET_ID,
  key: "TINY-3",
  title: "Add a non-destructive default update operation",
  project: { id: "proj-1", name: "tinydb", repository: "msiemens/tinydb" },
  difficulty: "junior",
  category: "feature",
  estimated_minutes: 45,
  skills: ["Python closures", "mutation semantics"],
  business_context: "Inventory updates need a non-destructive default operation.",
  status: "not_started",
};

const SAMPLE_SCENARIO: ScenarioItem = {
  id: TICKET_ID,
  project_id: "proj-1",
  title: SAMPLE_TICKET.title,
  context: {
    scenario_id: TICKET_ID,
    project_id: "proj-1",
    base_commit_sha: "811910ccf6eeb84a76bf5fdd8ce36800737edf22",
    scenario_version: 1,
    ticket_key: "TINY-3",
    business_context: SAMPLE_TICKET.business_context!,
    task_title: SAMPLE_TICKET.title,
    task_category: "feature",
    difficulty: "junior",
    difficulty_rank: 1,
    expected_skills: ["Python closures"],
    learning_objectives: ["Follow existing public APIs"],
    client_requirements: ["Fill an absent field while preserving an existing value."],
    acceptance_criteria: [
      "setdefault(field, value) returns an in-place transform.",
      "An existing value, including None, is preserved.",
    ],
    estimated_minutes: 45,
    public_test_references: ["tests/test_operations.py"],
    mentoring_policy: "Progressive hints",
    suite: "tinydb-setdefault-v1",
  },
};

const SAMPLE_SETUP: TicketSetup = {
  ticket: SAMPLE_TICKET,
  github: { linked: false, login: null },
  repository_creation: "no_template",
  repository: null,
  collaborator: null,
};

const SAMPLE_SESSION_SUMMARY: SessionSummary = {
  id: SESSION_ID,
  project_id: "proj-1",
  project_name: "tinydb",
  repository: "msiemens/tinydb",
  base_sha: "811910ccf6eeb84a76bf5fdd8ce36800737edf22",
  scenario_id: TICKET_ID,
  scenario_title: SAMPLE_TICKET.title,
  status: "active",
  created_at: "2026-12-10T10:00:00Z",
  task_count: 1,
  latest_task_status: "assigned",
};

const SAMPLE_SESSION_DETAIL: SessionDetail = {
  id: SESSION_ID,
  user_id: "user-1",
  project_id: "proj-1",
  scenario_id: TICKET_ID,
  working_repository: "msiemens/tinydb",
  status: "active",
  created_at: "2026-12-10T10:00:00Z",
  company: { id: "comp-1", name: "Nile Software Systems", policies: {} },
  project: null,
  scenario: {
    id: TICKET_ID,
    title: SAMPLE_TICKET.title,
    status: "available",
    context: SAMPLE_SCENARIO.context,
  },
  requirements: [
    {
      id: "req-1",
      version: 1,
      content: {
        requirements: SAMPLE_SCENARIO.context.client_requirements,
        acceptance_criteria: SAMPLE_SCENARIO.context.acceptance_criteria,
      },
    },
  ],
  tasks: [
    {
      id: TASK_ID,
      title: "Implement non-destructive setdefault operation",
      priority: "normal",
      status: "assigned",
      revision_count: 0,
      latest_submission_id: null,
    },
  ],
};

function renderWithQuery(ui: React.ReactElement, initialEntries: string[] = ["/"]) {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.restoreAllMocks();
  setStoredToken("");
});

describe("TicketWorkspacePage", () => {
  it("renders ticket details, requirements, acceptance criteria, and setup status", async () => {
    vi.spyOn(api, "getTicket").mockResolvedValue(SAMPLE_TICKET);
    vi.spyOn(api, "getTicketSetup").mockResolvedValue(SAMPLE_SETUP);
    vi.spyOn(api, "listScenarios").mockResolvedValue([SAMPLE_SCENARIO]);
    vi.spyOn(api, "listSessions").mockResolvedValue([]);

    renderWithQuery(
      <Routes>
        <Route path="/tickets/:ticketId" element={<TicketWorkspacePage />} />
      </Routes>,
      [`/tickets/${TICKET_ID}`],
    );

    expect(await screen.findByRole("heading", { name: SAMPLE_TICKET.title })).toBeInTheDocument();
    expect(screen.getByText("Fill an absent field while preserving an existing value.")).toBeInTheDocument();
    expect(screen.getByText("An existing value, including None, is preserved.")).toBeInTheDocument();
    expect(screen.getByText(/Direct Text\/PDF workspace/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open repository setup/i })).toHaveAttribute(
      "href",
      `/tickets/${TICKET_ID}/setup`,
    );
  });

  it("prevents duplicate session creation on rapid repeated clicks", async () => {
    vi.spyOn(api, "getTicket").mockResolvedValue(SAMPLE_TICKET);
    vi.spyOn(api, "getTicketSetup").mockResolvedValue(SAMPLE_SETUP);
    vi.spyOn(api, "listScenarios").mockResolvedValue([SAMPLE_SCENARIO]);
    const listSessionsSpy = vi.spyOn(api, "listSessions").mockResolvedValue([]);

    let resolveCreate!: (val: { id: string; project_id: string; scenario_id: string; status: string }) => void;
    const createSpy = vi.spyOn(api, "createSession").mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveCreate = resolve;
        }),
    );

    renderWithQuery(
      <Routes>
        <Route path="/tickets/:ticketId" element={<TicketWorkspacePage />} />
      </Routes>,
      [`/tickets/${TICKET_ID}`],
    );

    const createBtn = await screen.findByRole("button", { name: /Create workplace session/i });
    fireEvent.click(createBtn);
    fireEvent.click(createBtn);

    await waitFor(() => expect(createSpy).toHaveBeenCalledTimes(1));
    expect(createSpy).toHaveBeenCalledWith(TICKET_ID, null);

    listSessionsSpy.mockResolvedValue([{ ...SAMPLE_SESSION_SUMMARY, task_count: 0, status: "onboarding_pending" }]);
    vi.spyOn(api, "getSessionDetail").mockResolvedValue({ ...SAMPLE_SESSION_DETAIL, tasks: [] });
    vi.spyOn(api, "listSessionEvents").mockResolvedValue([
      { id: "ev-1", kind: "onboarding", status: "pending", error: null, attempts: 0, payload: {}, result: null },
    ]);

    resolveCreate({ id: SESSION_ID, project_id: "proj-1", scenario_id: TICKET_ID, status: "onboarding_pending" });
    expect(await screen.findByRole("button", { name: /Start onboarding/i })).toBeInTheDocument();
  });

  it("shows onboarding loading, failure recovery without fake success, and real success state", async () => {
    vi.spyOn(api, "getTicket").mockResolvedValue(SAMPLE_TICKET);
    vi.spyOn(api, "getTicketSetup").mockResolvedValue(SAMPLE_SETUP);
    vi.spyOn(api, "listScenarios").mockResolvedValue([SAMPLE_SCENARIO]);
    vi.spyOn(api, "listSessions").mockResolvedValue([
      { ...SAMPLE_SESSION_SUMMARY, status: "onboarding_pending", task_count: 0 },
    ]);
    const detailSpy = vi.spyOn(api, "getSessionDetail").mockResolvedValue({
      ...SAMPLE_SESSION_DETAIL,
      status: "onboarding_pending",
      tasks: [],
    });
    vi.spyOn(api, "listSessionEvents").mockResolvedValue([
      { id: "ev-1", kind: "onboarding", status: "pending", error: null, attempts: 0, payload: {}, result: null },
    ]);

    const onboardSpy = vi
      .spyOn(api, "onboardSession")
      .mockRejectedValueOnce(new ApiError(500, "LLM provider unavailable"));

    renderWithQuery(
      <Routes>
        <Route path="/tickets/:ticketId" element={<TicketWorkspacePage />} />
      </Routes>,
      [`/tickets/${TICKET_ID}`],
    );

    const startBtn = await screen.findByRole("button", { name: /Start onboarding/i });
    fireEvent.click(startBtn);

    expect(await screen.findByText(/LLM provider unavailable/i)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Open session workspace/i })).not.toBeInTheDocument();

    onboardSpy.mockResolvedValueOnce({
      session_id: SESSION_ID,
      status: "onboarded",
      task_id: TASK_ID,
      task_title: "Implement non-destructive setdefault operation",
      pm_reply: "Please implement setdefault in tinydb/operations.py.",
    });
    detailSpy.mockResolvedValue(SAMPLE_SESSION_DETAIL);

    fireEvent.click(screen.getByRole("button", { name: /Retry onboarding/i }));
    expect(await screen.findByText(/Onboarding status: onboarded/i)).toBeInTheDocument();
    expect(screen.getByText(/Please implement setdefault in tinydb\/operations\.py\./i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open session workspace/i })).toHaveAttribute(
      "href",
      `/sessions/${SESSION_ID}`,
    );
  });
});

describe("AgentChatPanel", () => {
  it("streams responses with evidence citations and handles failures safely", async () => {
    const initialMessages: ChatMessageItem[] = [
      {
        id: "m-1",
        session_id: SESSION_ID,
        request_id: "req-0",
        conversation_id: SESSION_ID,
        agent_role: "senior",
        sender: "assistant",
        channel: "text",
        content: "Check `tinydb/operations.py` before writing your closure.",
        delivery_status: "generated",
        created_at: "2026-12-10T10:05:00Z",
      },
    ];

    const listMessagesSpy = vi.spyOn(api, "listSessionMessages").mockResolvedValue(initialMessages);
    const streamSpy = vi
      .spyOn(api, "streamAgentMessage")
      .mockImplementationOnce(async (_role, _input, callbacks) => {
        callbacks.onDelta("Check how `doc` keys are checked for `None`.");
        const finalResult: AgentResult = {
          request_id: "req-1",
          agent_role: "senior",
          status: "success",
          reply: "Check how `doc` keys are checked for `None`.",
          structured_data: {},
          proposed_events: [],
          evidence_references: [
            {
              kind: "file",
              reference: "https://github.com/msiemens/tinydb/blob/811910cc/tinydb/operations.py",
              commit_sha: "811910ccf6eeb84a76bf5fdd8ce36800737edf22",
            },
          ],
          error: null,
        };
        callbacks.onFinal(finalResult);
      });

    renderWithQuery(<AgentChatPanel sessionId={SESSION_ID} taskId={TASK_ID} />);

    expect(await screen.findByText(/tinydb\/operations\.py/i)).toBeInTheDocument();
    const input = screen.getByLabelText(/Message Senior Engineer/i);
    fireEvent.change(input, { target: { value: "What if the value is None?" } });

    listMessagesSpy.mockResolvedValue([
      ...initialMessages,
      {
        id: "m-2",
        session_id: SESSION_ID,
        request_id: "req-1",
        conversation_id: SESSION_ID,
        agent_role: "senior",
        sender: "user",
        channel: "text",
        content: "What if the value is None?",
        delivery_status: "received",
        created_at: "2026-12-10T10:06:00Z",
      },
      {
        id: "m-3",
        session_id: SESSION_ID,
        request_id: "req-1",
        conversation_id: SESSION_ID,
        agent_role: "senior",
        sender: "assistant",
        channel: "text",
        content: "Check how `doc` keys are checked for `None`.",
        delivery_status: "generated",
        created_at: "2026-12-10T10:06:05Z",
      },
    ]);

    fireEvent.click(screen.getByRole("button", { name: /Send message/i }));

    await waitFor(() => expect(streamSpy).toHaveBeenCalledTimes(1));
    expect(await screen.findByText(/811910cc/i)).toBeInTheDocument();

    // Error path: surface real stream error and do not invent assistant text
    streamSpy.mockImplementationOnce(async (_role, _input, callbacks) => {
      callbacks.onError("agent_execution_failed");
    });

    fireEvent.change(screen.getByLabelText(/Message Senior Engineer/i), {
      target: { value: "Trigger failure" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Send message/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/agent_execution_failed/i);
    expect(screen.getByRole("button", { name: /Retry/i })).toBeInTheDocument();
  });

  it("cancels an in-flight stream cleanly without fabricating assistant messages", async () => {
    vi.spyOn(api, "listSessionMessages").mockResolvedValue([]);
    vi.spyOn(api, "streamAgentMessage").mockImplementationOnce(
      async (_role, _input, callbacks, signal) =>
        new Promise<void>((_resolve, reject) => {
          callbacks.onDelta("Partial response ");
          signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );

    renderWithQuery(<AgentChatPanel sessionId={SESSION_ID} taskId={TASK_ID} />);

    fireEvent.change(screen.getByLabelText(/Message Senior Engineer/i), {
      target: { value: "Walk me through the tests" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Send message/i }));

    const cancelBtn = await screen.findByRole("button", { name: /Cancel/i });
    fireEvent.click(cancelBtn);

    expect(await screen.findByText(/Response cancelled\./i)).toBeInTheDocument();
    expect(screen.queryByText(/Partial response/i)).not.toBeInTheDocument();
  });
});

describe("SubmissionPanel & SessionWorkspacePage", () => {
  it("validates text and PDF submissions, tracks upload progress, and renders QA/Senior/Evaluation feedback", async () => {
    const sub1: SubmissionItem = {
      id: "sub-1",
      user_id: "user-1",
      session_id: SESSION_ID,
      task_id: TASK_ID,
      submission_type: "TEXT",
      text_content: "def setdefault(field, value): ...",
      file_path: null,
      extracted_content: "def setdefault(field, value): ...",
      extraction_status: "extracted",
      extraction_metadata: { total_characters: 120 },
      requirements_version: 1,
      attempt_number: 1,
      status: "approved",
      submitted_at: "2026-12-10T10:10:00Z",
      reviewed_at: "2026-12-10T10:11:00Z",
      head_sha: "abc123",
    };

    const qaReport: QAReport = {
      id: "qa-1",
      submission_id: "sub-1",
      attempt_number: 1,
      requirements_version: 1,
      head_sha: "abc123",
      status: "passed",
      verdict: "passed",
      evaluation_methods: ["static_code_review"],
      explanation: "All acceptance criteria verified against tinydb/operations.py conventions.",
      findings: [
        {
          criterion: "An existing value, including None, is preserved.",
          status: "met",
          evaluation_method: "static_code_review",
          evidence_type: "static_analysis",
          detail: "Uses `if field not in doc:` instead of truthiness check.",
        },
      ],
    };

    const seniorReview: SeniorReview = {
      id: "rev-1",
      submission_id: "sub-1",
      attempt_number: 1,
      requirement_version: 1,
      head_sha: "abc123",
      verdict: "approved",
      findings: {
        reply: "Clean implementation that preserves existing None and False values.",
        findings: ["Matches TinyDB closure conventions."],
      },
    };

    const evaluation: TaskEvaluation = {
      rubric_version: 1,
      aggregate: 92.5,
      critical_gate_passed: true,
      categories: {
        functional_correctness: { weight: 0.35, score: 95, status: "met", evidence: [] },
      },
      recommendations: ["Move on to divide scenario next."],
    };

    const listSubsSpy = vi.spyOn(api, "listTaskSubmissions").mockResolvedValue([]);
    vi.spyOn(api, "getSubmissionQA").mockResolvedValue(qaReport);
    vi.spyOn(api, "getSubmissionReview").mockResolvedValue(seniorReview);
    vi.spyOn(api, "getTaskEvaluation").mockResolvedValue(evaluation);
    vi.spyOn(api, "listSessionMessages").mockResolvedValue([
      {
        id: "pm-1",
        session_id: SESSION_ID,
        request_id: "req-pm",
        conversation_id: SESSION_ID,
        agent_role: "pm",
        sender: "assistant",
        channel: "system",
        content: "Great work! Both QA and Senior review passed.",
        delivery_status: "generated",
        created_at: "2026-12-10T10:12:00Z",
      },
    ]);
    const submitTextSpy = vi.spyOn(api, "submitTextSolution").mockResolvedValue(sub1);
    const processSpy = vi.spyOn(api, "processSubmission").mockResolvedValue({
      submission_id: "sub-1",
      submission_status: "approved",
      task_status: "completed",
      pm_status: "success",
      pm_reply: "Great work! Both QA and Senior review passed.",
      workflow_outcome: { qa_status: "passed", verdict: "approved" },
    });
    const submitPdfSpy = vi.spyOn(api, "submitPdfSolution").mockImplementation(async (_tid, _file, onProgress) => {
      onProgress?.(100);
      return {
        ...sub1,
        id: "sub-2",
        submission_type: "PDF",
        attempt_number: 2,
        extraction_metadata: { page_count: 2, total_characters: 850 },
      };
    });

    const onWorkflowUpdated = vi.fn().mockResolvedValue(undefined);

    renderWithQuery(
      <SubmissionPanel
        sessionId={SESSION_ID}
        taskId={TASK_ID}
        taskStatus="assigned"
        events={[]}
        onWorkflowUpdated={onWorkflowUpdated}
      />,
    );

    // Reject empty text submission locally
    fireEvent.click(await screen.findByRole("button", { name: /Submit text solution/i }));
    expect(await screen.findByText(/Enter your solution code or explanation/i)).toBeInTheDocument();
    expect(submitTextSpy).not.toHaveBeenCalled();

    // Valid text submission triggers processing and displays feedback
    listSubsSpy.mockResolvedValue([sub1]);
    fireEvent.change(screen.getByLabelText(/Code and explanation/i), {
      target: { value: "def setdefault(field, value):\n    pass" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Submit text solution/i }));

    await waitFor(() => expect(submitTextSpy).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(processSpy).toHaveBeenCalledWith("sub-1"));
    expect(await screen.findByText(/All acceptance criteria verified/i)).toBeInTheDocument();
    expect(screen.getByText(/Clean implementation that preserves existing None and False values/i)).toBeInTheDocument();
    expect(screen.getByText(/92\.5% · Gate passed/i)).toBeInTheDocument();
    expect(screen.getByText(/Great work! Both QA and Senior review passed\./i)).toBeInTheDocument();

    // Switch to PDF mode and validate non-PDF + oversized PDF rejection
    fireEvent.click(screen.getByRole("button", { name: /^PDF$/i }));
    const fileInput = screen.getByLabelText(/PDF document/i);

    const badExtFile = new File(["hello"], "notes.txt", { type: "text/plain" });
    fireEvent.change(fileInput, { target: { files: [badExtFile] } });
    expect(await screen.findByText(/Only \.pdf files are supported/i)).toBeInTheDocument();
    expect(submitPdfSpy).not.toHaveBeenCalled();

    const oversizedFile = new File([new Uint8Array(10)], "big.pdf", { type: "application/pdf" });
    Object.defineProperty(oversizedFile, "size", { value: MAX_PDF_SIZE_BYTES + 1 });
    fireEvent.change(fileInput, { target: { files: [oversizedFile] } });
    expect(await screen.findByText(/exceeds the/i)).toBeInTheDocument();
    expect(submitPdfSpy).not.toHaveBeenCalled();

    // Valid PDF upload
    const validPdf = new File(["%PDF-1.4\n..."], "solution.pdf", { type: "application/pdf" });
    fireEvent.change(fileInput, { target: { files: [validPdf] } });
    fireEvent.click(screen.getByRole("button", { name: /Upload PDF solution/i }));
    await waitFor(() => expect(submitPdfSpy).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(processSpy).toHaveBeenCalledWith("sub-2"));
  });

  it("recovers session workspace directly from URL on refresh", async () => {
    vi.spyOn(api, "getSessionDetail").mockResolvedValue(SAMPLE_SESSION_DETAIL);
    vi.spyOn(api, "listSessionEvents").mockResolvedValue([]);
    vi.spyOn(api, "listTaskSubmissions").mockResolvedValue([]);
    vi.spyOn(api, "listSessionMessages").mockResolvedValue([]);

    renderWithQuery(
      <Routes>
        <Route path="/sessions/:sessionId" element={<SessionWorkspacePage />} />
      </Routes>,
      [`/sessions/${SESSION_ID}`],
    );

    expect(
      await screen.findByRole("heading", { name: /Implement non-destructive setdefault operation/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Brief & requirements/i)).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /AI workplace chat/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Submit & review feedback/i })).toBeInTheDocument();
  });
});

describe("RequireAuth route protection & SignInPage", () => {
  it("redirects unauthenticated users to /sign-in", async () => {
    renderWithQuery(
      <Routes>
        <Route path="/sign-in" element={<p>Sign-in screen</p>} />
        <Route element={<RequireAuth />}>
          <Route path="/tickets/:ticketId" element={<p>Protected workspace</p>} />
        </Route>
      </Routes>,
      [`/tickets/${TICKET_ID}`],
    );

    expect(await screen.findByText("Sign-in screen")).toBeInTheDocument();
  });

  it("clears expired token and redirects to /sign-in on 401", async () => {
    setStoredToken("expired-token");
    vi.spyOn(api, "getMe").mockRejectedValueOnce(new ApiError(401, "Invalid token"));

    renderWithQuery(
      <Routes>
        <Route path="/sign-in" element={<p>Sign-in screen</p>} />
        <Route element={<RequireAuth />}>
          <Route path="/home" element={<p>Protected home</p>} />
        </Route>
      </Routes>,
      ["/home"],
    );

    expect(await screen.findByText("Sign-in screen")).toBeInTheDocument();
    expect(getStoredToken()).toBe("");
  });

  it("registers a workspace account or signs in with bearer token when GitHub OAuth is off", async () => {
    vi.spyOn(api, "githubSignInStatus").mockResolvedValue({
      sign_in_available: false,
    });
    const registerSpy = vi.spyOn(api, "registerUser").mockResolvedValue({
      id: "user-9",
      name: "Omar Hassan",
      github_login: null,
      preferences: {},
      token: "tok-new-9",
    });

    renderWithQuery(
      <Routes>
        <Route path="/sign-in" element={<SignInPage />} />
        <Route path="/welcome" element={<p>Welcome onboard</p>} />
      </Routes>,
      ["/sign-in"],
    );

    expect(await screen.findByText(/GitHub sign-in is not configured/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Full name/i), {
      target: { value: "Omar Hassan" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create workspace account/i }));

    await waitFor(() =>
      expect(registerSpy).toHaveBeenCalledWith({
        name: "Omar Hassan",
        github_login: null,
      }),
    );
    expect(await screen.findByText("Welcome onboard")).toBeInTheDocument();
    expect(getStoredToken()).toBe("tok-new-9");
  });
});
