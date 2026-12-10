import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Check, CircleAlert, GitBranch, Play, RefreshCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Button, ButtonLink, ErrorPanel, TicketStatusText, TitleBlock } from "../components/ui";
import { TicketType } from "../components/ui/TicketType";
import { api, ApiError } from "../lib/api";
import { difficultyLabel, estimateLabel } from "../lib/tickets";
import { findSessionForTicket, formatLabel, latestOnboardingEvent } from "../lib/workplace";
import { PageHead } from "./PageHead";

export function TicketWorkspacePage() {
  const { ticketId = "" } = useParams();
  const queryClient = useQueryClient();
  const creatingRef = useRef(false);
  const [onboardingResult, setOnboardingResult] = useState<{
    status: string;
    taskTitle: string | null;
    pmReply?: string;
  } | null>(null);
  const [onboardingError, setOnboardingError] = useState<string | null>(null);
  const [pollingOnboarding, setPollingOnboarding] = useState(false);

  const ticketQuery = useQuery({
    queryKey: ["ticket", ticketId],
    queryFn: () => api.getTicket(ticketId),
    enabled: Boolean(ticketId),
    retry: false,
  });

  const setupQuery = useQuery({
    queryKey: ["setup", ticketId],
    queryFn: () => api.getTicketSetup(ticketId),
    enabled: Boolean(ticketId),
    retry: false,
  });

  const scenariosQuery = useQuery({
    queryKey: ["scenarios"],
    queryFn: api.listScenarios,
  });

  const sessionsQuery = useQuery({
    queryKey: ["sessions"],
    queryFn: api.listSessions,
  });

  const activeSessionSummary = findSessionForTicket(sessionsQuery.data, ticketId);
  const activeSessionId = activeSessionSummary?.id ?? null;

  const sessionDetailQuery = useQuery({
    queryKey: ["session-detail", activeSessionId],
    queryFn: () => api.getSessionDetail(activeSessionId!),
    enabled: Boolean(activeSessionId),
  });

  const sessionEventsQuery = useQuery({
    queryKey: ["session-events", activeSessionId],
    queryFn: () => api.listSessionEvents(activeSessionId!),
    enabled: Boolean(activeSessionId),
  });

  const onboardingEvent = latestOnboardingEvent(sessionEventsQuery.data);
  const assignedTask = sessionDetailQuery.data?.tasks?.[0] ?? null;

  const onboardMutation = useMutation({
    mutationFn: (sessionId: string) => api.onboardSession(sessionId),
    onMutate: () => {
      setOnboardingError(null);
    },
    onSuccess: async (res) => {
      setPollingOnboarding(false);
      setOnboardingResult({
        status: res.status,
        taskTitle: res.task_title,
        pmReply: res.pm_reply,
      });
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["sessions"] }),
        queryClient.invalidateQueries({ queryKey: ["tickets"] }),
        queryClient.invalidateQueries({ queryKey: ["ticket", ticketId] }),
        queryClient.invalidateQueries({ queryKey: ["session-detail", res.session_id] }),
        queryClient.invalidateQueries({ queryKey: ["session-events", res.session_id] }),
      ]);
    },
    onError: async (err, sessionId) => {
      if (err instanceof ApiError && err.status === 409) {
        setPollingOnboarding(true);
        setOnboardingError(null);
        return;
      }
      setPollingOnboarding(false);
      setOnboardingError(
        err instanceof Error ? err.message : "Onboarding failed before a task could be assigned.",
      );
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["session-detail", sessionId] }),
        queryClient.invalidateQueries({ queryKey: ["session-events", sessionId] }),
      ]);
    },
  });

  const createSessionMutation = useMutation({
    mutationFn: async () => {
      const latestSessions = await api.listSessions();
      const existing = findSessionForTicket(latestSessions, ticketId);
      if (existing) {
        return { id: existing.id, alreadyExisted: true };
      }
      const created = await api.createSession(ticketId, null);
      return { id: created.id, alreadyExisted: false };
    },
    onSuccess: async ({ id }) => {
      creatingRef.current = false;
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["sessions"] }),
        queryClient.invalidateQueries({ queryKey: ["session-detail", id] }),
        queryClient.invalidateQueries({ queryKey: ["session-events", id] }),
      ]);
    },
    onError: () => {
      creatingRef.current = false;
    },
  });

  // Poll onboarding progress if 409 WorkflowBusy or background worker is actively running onboarding.
  useEffect(() => {
    const isRunningEvent = onboardingEvent?.status === "running";
    if (!activeSessionId || (!pollingOnboarding && !isRunningEvent) || assignedTask) {
      return;
    }

    const timer = window.setInterval(async () => {
      const [detailRes, eventsRes] = await Promise.all([
        sessionDetailQuery.refetch(),
        sessionEventsQuery.refetch(),
      ]);
      const nextEvent = latestOnboardingEvent(eventsRes.data);
      const nextTask = detailRes.data?.tasks?.[0];
      if (nextTask || nextEvent?.status === "done") {
        setPollingOnboarding(false);
        setOnboardingResult({
          status: "onboarded",
          taskTitle: nextTask?.title ?? null,
        });
        await queryClient.invalidateQueries({ queryKey: ["sessions"] });
        await queryClient.invalidateQueries({ queryKey: ["tickets"] });
      } else if (nextEvent?.status === "failed") {
        setPollingOnboarding(false);
        setOnboardingError(nextEvent.error || "Background onboarding failed. You can retry now.");
      }
    }, 2000);

    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeSessionId, pollingOnboarding, onboardingEvent?.status, assignedTask]);

  function handleCreateSession() {
    if (creatingRef.current || createSessionMutation.isPending || activeSessionId) {
      return;
    }
    creatingRef.current = true;
    createSessionMutation.mutate();
  }

  const notFound = ticketQuery.error instanceof ApiError && ticketQuery.error.status === 404;
  const ticket = ticketQuery.data;
  const scenarioMatch = scenariosQuery.data?.find((item) => item.id === ticketId);
  const latestRequirement = sessionDetailQuery.data?.requirements?.[0];
  const requirements =
    latestRequirement?.content.requirements ?? scenarioMatch?.context.client_requirements ?? [];
  const acceptanceCriteria =
    latestRequirement?.content.acceptance_criteria ?? scenarioMatch?.context.acceptance_criteria ?? [];
  const publicTests = scenarioMatch?.context.public_test_references ?? [];

  const setupData = setupQuery.data;
  const setupSummary = (() => {
    if (setupQuery.isPending) return "Checking setup status…";
    if (setupQuery.isError) return "Setup status unavailable";
    if (!setupData) return "Not checked";
    if (setupData.repository?.status === "ready") {
      return setupData.collaborator === "accepted"
        ? `Ready (${setupData.repository.full_name})`
        : `Created (${setupData.repository.full_name} · invite ${setupData.collaborator ?? "pending"})`;
    }
    if (setupData.repository_creation === "no_template") {
      return "Direct Text/PDF workspace (no GitHub template configured)";
    }
    if (setupData.repository_creation === "not_configured") {
      return "Direct Text/PDF workspace (GitHub repository setup not enabled on server)";
    }
    if (setupData.repository?.status === "failed") {
      return `Setup failed: ${setupData.repository.error || "Check repository setup"}`;
    }
    return setupData.github.linked
      ? "Optional GitHub repository ready to create"
      : "Direct Text/PDF ready (GitHub link optional)";
  })();

  const onboardingBusy =
    onboardMutation.isPending || pollingOnboarding || onboardingEvent?.status === "running";

  return (
    <>
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <ol>
          <li>
            <Link to="/tickets">Tickets</Link>
          </li>
          {ticket?.key && (
            <li aria-current="page">
              <span className="mono">{ticket.key}</span>
            </li>
          )}
        </ol>
      </nav>

      <PageHead title={ticket ? ticket.title : "Ticket workspace"}>
        {ticket
          ? ticket.business_context || "Review requirements, check setup, and run your workplace session."
          : undefined}
      </PageHead>

      {ticketQuery.isPending && (
        <div className="panel skeleton" aria-busy="true" aria-label="Loading ticket">
          <span />
          <span />
          <span />
        </div>
      )}

      {notFound && (
        <ErrorPanel title="Ticket not found" action={<ButtonLink to="/tickets">Back to tickets</ButtonLink>}>
          This ticket does not exist or is not available yet.
        </ErrorPanel>
      )}

      {ticketQuery.isError && !notFound && (
        <ErrorPanel title="Could not load ticket" action={<Button onClick={() => ticketQuery.refetch()}>Try again</Button>}>
          The server did not answer. Check your connection, then try again.
        </ErrorPanel>
      )}

      {ticket && (
        <div className="split">
          <div className="stack">
            <section className="panel stack-sm" aria-labelledby="requirements-heading">
              <div className="section-row">
                <h2 id="requirements-heading" className="t-title">
                  Requirements & acceptance criteria
                </h2>
                {latestRequirement && (
                  <span className="mono muted t-body-sm">Requirements v{latestRequirement.version}</span>
                )}
              </div>

              {requirements.length === 0 && acceptanceCriteria.length === 0 ? (
                <p className="muted t-body-sm">
                  {scenariosQuery.isPending
                    ? "Loading scenario requirements…"
                    : "Requirements appear here once scenario details finish loading."}
                </p>
              ) : (
                <>
                  {requirements.length > 0 && (
                    <div className="stack-sm">
                      <h3 className="context-title">Client requirements</h3>
                      <ul className="plain-list">
                        {requirements.map((req, idx) => (
                          <li key={idx}>{req}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {acceptanceCriteria.length > 0 && (
                    <div className="stack-sm">
                      <h3 className="context-title">Acceptance criteria</h3>
                      <ul className="plain-list">
                        {acceptanceCriteria.map((criterion, idx) => (
                          <li key={idx}>{criterion}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {publicTests.length > 0 && (
                    <p className="t-body-sm muted mono">
                      Reference tests: {publicTests.join(", ")}
                    </p>
                  )}
                </>
              )}
            </section>

            <section className="panel stack-sm" aria-labelledby="session-heading">
              <div className="section-row">
                <div>
                  <h2 id="session-heading" className="t-title">
                    Workplace session & onboarding
                  </h2>
                  <p className="muted t-body-sm">
                    Create a session and run Client + PM onboarding to receive your assigned task.
                  </p>
                </div>
                {activeSessionId && (
                  <Button
                    onClick={() => {
                      void sessionDetailQuery.refetch();
                      void sessionEventsQuery.refetch();
                    }}
                    icon={<RefreshCw className="icon" aria-hidden="true" />}
                  >
                    Refresh
                  </Button>
                )}
              </div>

              {sessionsQuery.isPending && <p className="muted t-body-sm">Checking existing sessions…</p>}

              {sessionsQuery.isError && (
                <ErrorPanel title="Could not check sessions" action={<Button onClick={() => sessionsQuery.refetch()}>Try again</Button>}>
                  {sessionsQuery.error instanceof Error ? sessionsQuery.error.message : "Failed to load sessions."}
                </ErrorPanel>
              )}

              {!sessionsQuery.isPending && !activeSessionId && (
                <div className="stack-sm">
                  <p>
                    No workplace session exists for this ticket yet. Start a session to brief the AI Client and Project Manager.
                  </p>
                  {createSessionMutation.isError && (
                    <ErrorPanel title="Could not create session">
                      {createSessionMutation.error instanceof Error
                        ? createSessionMutation.error.message
                        : "Session creation failed."}
                    </ErrorPanel>
                  )}
                  <div className="action-row">
                    <Button
                      variant="primary"
                      onClick={handleCreateSession}
                      disabled={createSessionMutation.isPending}
                      icon={<Play className="icon" aria-hidden="true" />}
                    >
                      {createSessionMutation.isPending ? "Creating session…" : "Create workplace session"}
                    </Button>
                  </div>
                </div>
              )}

              {activeSessionId && (
                <div className="stack-sm">
                  <TitleBlock
                    cells={[
                      { label: "Session ID", value: activeSessionId.slice(0, 8), mono: true },
                      {
                        label: "Session status",
                        value: formatLabel(sessionDetailQuery.data?.status ?? activeSessionSummary?.status ?? "active"),
                      },
                      {
                        label: "Onboarding",
                        value: assignedTask
                          ? "Completed"
                          : onboardingBusy
                            ? "Running"
                            : onboardingEvent?.status === "failed"
                              ? "Failed"
                              : formatLabel(onboardingEvent?.status ?? "pending"),
                      },
                      ...(assignedTask
                        ? [{ label: "Task status", value: formatLabel(assignedTask.status) }]
                        : []),
                    ]}
                  />

                  {onboardingBusy && (
                    <p className="muted t-body-sm" role="status" aria-live="polite">
                      Running onboarding with Client and Project Manager…
                    </p>
                  )}

                  {onboardingError && (
                    <ErrorPanel title="Onboarding failed">{onboardingError}</ErrorPanel>
                  )}
                  {!onboardingError && !onboardingBusy && onboardingEvent?.status === "failed" && !assignedTask && (
                    <ErrorPanel title="Onboarding did not finish">
                      {onboardingEvent.error || "The onboarding event failed. Retry to assign your task."}
                    </ErrorPanel>
                  )}

                  {onboardingResult && (
                    <div className="feedback-block stack-sm" role="status">
                      <p className="verdict verdict-pass">
                        <Check className="icon" aria-hidden="true" />
                        Onboarding status: {formatLabel(onboardingResult.status)}
                        {onboardingResult.taskTitle ? ` — ${onboardingResult.taskTitle}` : ""}
                      </p>
                      {onboardingResult.pmReply && <p>{onboardingResult.pmReply}</p>}
                    </div>
                  )}

                  {assignedTask ? (
                    <div className="action-row">
                      <ButtonLink variant="primary" to={`/sessions/${activeSessionId}`}>
                        Open session workspace
                        <ArrowRight className="icon" aria-hidden="true" />
                      </ButtonLink>
                    </div>
                  ) : (
                    <div className="action-row">
                      <Button
                        variant="primary"
                        onClick={() => onboardMutation.mutate(activeSessionId)}
                        disabled={onboardingBusy}
                        icon={<Play className="icon" aria-hidden="true" />}
                      >
                        {onboardingBusy
                          ? "Onboarding in progress…"
                          : onboardingError || onboardingEvent?.status === "failed"
                            ? "Retry onboarding"
                            : "Start onboarding"}
                      </Button>
                      <ButtonLink to={`/sessions/${activeSessionId}`}>
                        Inspect session
                      </ButtonLink>
                    </div>
                  )}
                </div>
              )}
            </section>
          </div>

          <aside className="stack-sm" aria-label="Ticket details">
            <h2 className="sr-only">Details</h2>
            <TitleBlock
              cells={[
                { label: "Status", value: <TicketStatusText status={ticket.status} />, wide: true },
                { label: "Type", value: <TicketType category={ticket.category} />, wide: !ticket.key },
                ...(ticket.key ? [{ label: "Key", value: ticket.key, mono: true }] : []),
                { label: "Project", value: ticket.project.repository, mono: true, wide: true },
                { label: "Difficulty", value: difficultyLabel(ticket.difficulty) },
                { label: "Estimate", value: estimateLabel(ticket.estimated_minutes), mono: true },
                ...(ticket.skills.length ? [{ label: "Skills", value: ticket.skills.join(", "), wide: true }] : []),
              ]}
            />

            <section className="panel context" aria-labelledby="setup-summary-title">
              <h3 id="setup-summary-title" className="context-title">
                Repository setup
              </h3>
              <p className="t-body-sm">
                {setupQuery.isError ? (
                  <span className="field-error">
                    <CircleAlert className="icon" aria-hidden="true" size={14} />
                    {setupSummary}
                  </span>
                ) : (
                  setupSummary
                )}
              </p>
              <div className="action-row">
                <ButtonLink
                  to={`/tickets/${ticketId}/setup`}
                  icon={<GitBranch className="icon" aria-hidden="true" />}
                >
                  Open repository setup
                </ButtonLink>
              </div>
            </section>
          </aside>
        </div>
      )}
    </>
  );
}
