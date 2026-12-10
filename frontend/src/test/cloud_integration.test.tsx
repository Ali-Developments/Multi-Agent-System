import { TooltipProvider } from "@radix-ui/react-tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RequireAuth } from "../components/shell/RequireAuth";
import { api, ApiError, getStoredToken, MAX_PDF_SIZE_BYTES, setStoredToken } from "../lib/api";
import { notify } from "../lib/notify";
import { SignInPage } from "../pages/SignInPage";
import { WorkspacePage } from "../pages/WorkspacePage";
import type {
  AgentResult,
  ChatMessageItem,
  Interview,
  QAReport,
  SeniorReview,
  SessionDetail,
  SessionSummary,
  SubmissionItem,
  TaskEvaluation,
} from "../types/api";
import type { Ticket } from "../types/tickets";

const TICKET_ID = "344c3c04-b91e-57bd-b2fd-cbd530f6467f";
const SESSION_ID = "377fea31-f16a-411a-aeca-f6fb2948fd22";
const TASK_ID = "cc7d2133-7fca-4cf9-b8bb-1c4ea23607e7";
const SUB_ID = "sub-1";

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
    context: {
      scenario_id: TICKET_ID,
      project_id: "proj-1",
      base_commit_sha: "811910ccf6eeb84a76bf5fdd8ce36800737edf22",
      scenario_version: 1,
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
  },
  requirements: [
    {
      id: "req-1",
      version: 1,
      content: {
        requirements: ["Fill an absent field while preserving an existing value."],
        acceptance_criteria: [
          "setdefault(field, value) returns an in-place transform.",
          "An existing value, including None, is preserved.",
        ],
      },
    },
  ],
  tasks: [
    {
      id: TASK_ID,
      title: "Implement non-destructive setdefault operation",
      priority: "normal",
      status: "completed",
      revision_count: 1,
      latest_submission_id: SUB_ID,
    },
  ],
};

function renderApp(ui: React.ReactElement, initialEntries: string[] = ["/"]) {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={client}>
      <TooltipProvider delayDuration={300}>
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.restoreAllMocks();
  setStoredToken("");
});

describe("SignInPage & RequireAuth", () => {
  it("supports direct demo registration when GitHub OAuth is disabled", async () => {
    vi.spyOn(api, "githubSignInStatus").mockResolvedValue({ sign_in_available: false });
    const regSpy = vi.spyOn(api, "registerUser").mockResolvedValue({
      id: "u-1",
      name: "Omar Hassan",
      github_login: null,
      preferences: {},
      token: "tok-demo-1",
    });

    renderApp(
      <Routes>
        <Route path="/sign-in" element={<SignInPage />} />
        <Route path="/home" element={<p>Home screen</p>} />
      </Routes>,
      ["/sign-in"],
    );

    expect(await screen.findByLabelText(/Your name/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Your name/i), { target: { value: "Omar Hassan" } });
    fireEvent.click(screen.getByRole("button", { name: /Start the demo/i }));

    await waitFor(() => expect(regSpy).toHaveBeenCalledWith({ name: "Omar Hassan" }));
    expect(await screen.findByText("Home screen")).toBeInTheDocument();
    expect(getStoredToken()).toBe("tok-demo-1");
  });

  it("redirects unauthenticated users and handles 401 unauthorized expiry", async () => {
    setStoredToken("expired-token");
    vi.spyOn(api, "getMe").mockRejectedValueOnce(new ApiError(401, "Invalid token"));

    renderApp(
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
});

describe("WorkspacePage preservation & hardening", () => {
  it("prevents duplicate session creation on rapid clicks", async () => {
    vi.spyOn(api, "listTickets").mockResolvedValue([SAMPLE_TICKET]);
    vi.spyOn(api, "listSessions").mockResolvedValue([]);
    let resolveCreate: ((v: { id: string; project_id: string; scenario_id: string; status: string }) => void) | null =
      null;
    const createSpy = vi.spyOn(api, "createSession").mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveCreate = resolve;
        }),
    );

    renderApp(
      <Routes>
        <Route path="/tickets/:ticketId/setup" element={<WorkspacePage />} />
      </Routes>,
      [`/tickets/${TICKET_ID}/setup`],
    );

    const startBtn = await screen.findByRole("button", { name: /Start ticket/i });
    fireEvent.click(startBtn);
    fireEvent.click(startBtn);
    await waitFor(() => expect(createSpy).toHaveBeenCalledTimes(1));

    resolveCreate!({
      id: SESSION_ID,
      project_id: "proj-1",
      scenario_id: TICKET_ID,
      status: "onboarding_pending",
    });
  });

  it("preserves VoiceCall, Interactive QA/Senior discussion, and validates PDF uploads", async () => {
    const summary: SessionSummary = {
      id: SESSION_ID,
      project_id: "proj-1",
      project_name: "tinydb",
      repository: "msiemens/tinydb",
      base_sha: "811910cc",
      scenario_id: TICKET_ID,
      scenario_title: SAMPLE_TICKET.title,
      status: "active",
      created_at: "2026-12-10T10:00:00Z",
      task_count: 1,
      latest_task_status: "changes_requested",
    };
    const inReviewSession: SessionDetail = {
      ...SAMPLE_SESSION_DETAIL,
      tasks: [
        {
          id: TASK_ID,
          title: "Implement non-destructive setdefault operation",
          priority: "normal",
          status: "changes_requested",
          revision_count: 1,
          latest_submission_id: SUB_ID,
        },
      ],
    };
    const msgs: ChatMessageItem[] = [
      {
        id: "m-1",
        session_id: SESSION_ID,
        request_id: "r-1",
        conversation_id: SESSION_ID,
        agent_role: "senior",
        sender: "assistant",
        channel: "text",
        content: "Consider `None` values.",
        delivery_status: "generated",
        created_at: "2026-12-10T10:01:00Z",
      },
    ];
    const interview: Interview = {
      questions: ["Why use 'if field not in doc'?"],
      passed: true,
      score: 90,
      feedback: "Clear explanation.",
      discussion: "done",
    };
    const qa: QAReport = {
      id: "qa-1",
      submission_id: SUB_ID,
      attempt_number: 1,
      requirements_version: 1,
      head_sha: null,
      status: "passed",
      verdict: "passed",
      evaluation_methods: ["static_code_review"],
      explanation: "All checks passed.",
      counts: {},
      findings: [
        {
          criterion: "Preserves None",
          status: "met",
          evaluation_method: "static_code_review",
          evidence_type: "static_analysis",
          detail: "Checks key presence.",
        },
      ],
    };
    const review: SeniorReview = {
      id: "rev-1",
      submission_id: SUB_ID,
      attempt_number: 1,
      requirement_version: 1,
      head_sha: null,
      verdict: "approved",
      findings: { reply: "Clean implementation." },
    };
    const evaluation: TaskEvaluation = { aggregate: 92 };

    vi.spyOn(api, "listTickets").mockResolvedValue([SAMPLE_TICKET]);
    vi.spyOn(api, "listSessions").mockResolvedValue([summary]);
    vi.spyOn(api, "listSessionEvents").mockResolvedValue([]);
    vi.spyOn(api, "getSessionDetail").mockResolvedValue(inReviewSession);
    vi.spyOn(api, "listSessionMessages").mockResolvedValue(msgs);
    vi.spyOn(api, "getInterview").mockResolvedValue(interview);
    vi.spyOn(api, "getSubmissionQA").mockResolvedValue(qa);
    vi.spyOn(api, "getSubmissionReview").mockResolvedValue(review);
    vi.spyOn(api, "getTaskEvaluation").mockResolvedValue(evaluation);
    const notifyErrSpy = vi.spyOn(notify, "error").mockImplementation(() => {});
    const pdfSpy = vi.spyOn(api, "submitPdfSolution").mockResolvedValue({
      id: "sub-2",
      user_id: "u-1",
      session_id: SESSION_ID,
      task_id: TASK_ID,
      submission_type: "PDF",
      text_content: null,
      file_path: "artifacts/submissions/sub-2.pdf",
      extracted_content: "ok",
      extraction_status: "extracted",
      extraction_metadata: {},
      requirements_version: 1,
      attempt_number: 2,
      status: "submitted",
      submitted_at: "2026-12-10T10:05:00Z",
      reviewed_at: null,
    } as SubmissionItem);

    renderApp(
      <Routes>
        <Route path="/tickets/:ticketId/setup" element={<WorkspacePage />} />
      </Routes>,
      [`/tickets/${TICKET_ID}/setup`],
    );

    expect(await screen.findByText(/Your answers to QA/i)).toBeInTheDocument();
    expect(screen.getByText(/Passed · 90\/100/i)).toBeInTheDocument();
    expect(screen.getByText(/QA report/i)).toBeInTheDocument();
    expect(screen.getByText(/Senior engineer review/i)).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Senior engineer/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Voice call/i })).toBeInTheDocument();

    // Reject invalid non-PDF or oversized PDF before hitting upload endpoint
    const fileInput = screen.getByLabelText(/Or upload a PDF/i);
    const invalidTxt = new File(["hello"], "solution.txt", { type: "text/plain" });
    fireEvent.change(fileInput, { target: { files: [invalidTxt] } });
    fireEvent.click(screen.getByRole("button", { name: /Submit for review/i }));

    await waitFor(() => expect(notifyErrSpy).toHaveBeenCalledWith(expect.stringMatching(/valid \.pdf/i)));
    expect(pdfSpy).not.toHaveBeenCalled();

    const hugePdf = new File(["%PDF-1.4"], "huge.pdf", { type: "application/pdf" });
    Object.defineProperty(hugePdf, "size", { value: MAX_PDF_SIZE_BYTES + 10 });
    fireEvent.change(fileInput, { target: { files: [hugePdf] } });
    fireEvent.click(screen.getByRole("button", { name: /Submit for review/i }));

    await waitFor(() => expect(notifyErrSpy).toHaveBeenCalledWith(expect.stringMatching(/maximum size limit/i)));
    expect(pdfSpy).not.toHaveBeenCalled();

    // Accept valid PDF
    const goodPdf = new File(["%PDF-1.4"], "solution.pdf", { type: "application/pdf" });
    fireEvent.change(fileInput, { target: { files: [goodPdf] } });
    fireEvent.click(screen.getByRole("button", { name: /Submit for review/i }));

    await waitFor(() => expect(pdfSpy).toHaveBeenCalledWith(TASK_ID, goodPdf));
  });

  it("flushes SSE stream buffer tail on EOF and clears token on 401", async () => {
    setStoredToken("tok-live");
    const result: AgentResult = {
      request_id: "r-9",
      agent_role: "senior",
      status: "success",
      reply: "Done",
      structured_data: { reply: "Done" },
      proposed_events: [],
      evidence_references: [],
      error: null,
    };
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        const encoder = new TextEncoder();
        // Send data without trailing newline at stream end
        controller.enqueue(
          encoder.encode(
            `data: ${JSON.stringify({ type: "text_delta", text: "Done" })}\n` +
              `data: ${JSON.stringify({ type: "final", result })}`,
          ),
        );
        controller.close();
      },
    });
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } }),
    );

    const deltas: string[] = [];
    let finalRes: AgentResult | undefined;
    await api.streamAgentMessage(
      "senior",
      { session_id: SESSION_ID, conversation_id: SESSION_ID, message: "Hi" },
      {
        onDelta: (d) => deltas.push(d),
        onFinal: (r) => {
          finalRes = r;
        },
        onError: () => {},
      },
    );
    expect(deltas).toEqual(["Done"]);
    expect(finalRes?.reply).toBe("Done");

    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Invalid token" }), { status: 401 }),
    );
    await expect(api.listTickets()).rejects.toThrow(/Invalid token/i);
    expect(getStoredToken()).toBe("");
  });
});
