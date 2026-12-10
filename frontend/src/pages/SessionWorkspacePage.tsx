import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { GitBranch, Play, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Button, ButtonLink, ErrorPanel, Pipeline, TitleBlock } from "../components/ui";
import { AgentChatPanel } from "../components/workspace/AgentChatPanel";
import { SubmissionPanel } from "../components/workspace/SubmissionPanel";
import { api, ApiError } from "../lib/api";
import {
  derivePipelineStage,
  formatLabel,
  latestOnboardingEvent,
  WORKPLACE_PIPELINE_STAGES,
} from "../lib/workplace";
import { PageHead } from "./PageHead";

export function SessionWorkspacePage() {
  const { sessionId = "" } = useParams();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<"chat" | "submit">("chat");
  const [onboardError, setOnboardError] = useState<string | null>(null);
  const [pollingOnboarding, setPollingOnboarding] = useState(false);

  const sessionQuery = useQuery({
    queryKey: ["session-detail", sessionId],
    queryFn: () => api.getSessionDetail(sessionId),
    enabled: Boolean(sessionId),
    retry: false,
  });

  const eventsQuery = useQuery({
    queryKey: ["session-events", sessionId],
    queryFn: () => api.listSessionEvents(sessionId),
    enabled: Boolean(sessionId),
  });

  const session = sessionQuery.data;
  const primaryTask = session?.tasks?.[0] ?? null;
  const taskId = primaryTask?.id ?? null;

  const submissionsQuery = useQuery({
    queryKey: ["task-submissions", taskId],
    queryFn: () => api.listTaskSubmissions(taskId!),
    enabled: Boolean(taskId),
  });

  const latestSub =
    submissionsQuery.data?.length ? submissionsQuery.data[submissionsQuery.data.length - 1] : null;

  const latestQaQuery = useQuery({
    queryKey: ["submission-qa", latestSub?.id ?? null],
    queryFn: () => api.getSubmissionQA(latestSub!.id),
    enabled: Boolean(latestSub?.id),
    retry: false,
  });

  const latestReviewQuery = useQuery({
    queryKey: ["submission-review", latestSub?.id ?? null],
    queryFn: () => api.getSubmissionReview(latestSub!.id),
    enabled: Boolean(latestSub?.id),
    retry: false,
  });

  const onboardMutation = useMutation({
    mutationFn: () => api.onboardSession(sessionId),
    onMutate: () => setOnboardError(null),
    onSuccess: async () => {
      setPollingOnboarding(false);
      await Promise.all([
        sessionQuery.refetch(),
        eventsQuery.refetch(),
        queryClient.invalidateQueries({ queryKey: ["sessions"] }),
        queryClient.invalidateQueries({ queryKey: ["tickets"] }),
      ]);
    },
    onError: (err) => {
      if (err instanceof ApiError && err.status === 409) {
        setPollingOnboarding(true);
        return;
      }
      setPollingOnboarding(false);
      setOnboardError(err instanceof Error ? err.message : "Onboarding failed.");
    },
  });

  const onboardingEvent = latestOnboardingEvent(eventsQuery.data);
  useEffect(() => {
    const isRunning = onboardingEvent?.status === "running";
    if (!sessionId || primaryTask || (!pollingOnboarding && !isRunning)) return;
    const timer = window.setInterval(async () => {
      const [detailRes, evRes] = await Promise.all([sessionQuery.refetch(), eventsQuery.refetch()]);
      const nextEvent = latestOnboardingEvent(evRes.data);
      if (detailRes.data?.tasks?.[0] || nextEvent?.status === "done") {
        setPollingOnboarding(false);
      } else if (nextEvent?.status === "failed") {
        setPollingOnboarding(false);
        setOnboardError(nextEvent.error || "Onboarding failed.");
      }
    }, 2000);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, primaryTask, pollingOnboarding, onboardingEvent?.status]);

  async function refreshSessionState() {
    await Promise.all([
      sessionQuery.refetch(),
      eventsQuery.refetch(),
      queryClient.invalidateQueries({ queryKey: ["tickets"] }),
      queryClient.invalidateQueries({ queryKey: ["sessions"] }),
    ]);
  }

  const notFound =
    sessionQuery.error instanceof ApiError &&
    (sessionQuery.error.status === 404 || sessionQuery.error.status === 403);

  const stage = derivePipelineStage(
    primaryTask,
    latestSub,
    latestQaQuery.data ?? null,
    latestReviewQuery.data ?? null,
  );
  const latestRequirement = session?.requirements?.[0];
  const scenarioCtx = session?.scenario?.context;
  const ticketKey = scenarioCtx?.ticket_key;

  return (
    <>
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <ol>
          <li>
            <Link to="/tickets">Tickets</Link>
          </li>
          {session && (
            <li>
              <Link to={`/tickets/${session.scenario_id}`}>
                {ticketKey ? <span className="mono">{ticketKey}</span> : "Ticket workspace"}
              </Link>
            </li>
          )}
          <li aria-current="page">
            <span className="mono">Session</span>
          </li>
        </ol>
      </nav>

      <PageHead title={primaryTask?.title || session?.scenario?.title || "Workplace session"}>
        {scenarioCtx?.business_context ||
          (session?.project ? `Working in ${session.project.repository}` : undefined)}
      </PageHead>

      {sessionQuery.isPending && (
        <div className="panel skeleton" aria-busy="true" aria-label="Loading session workspace">
          <span />
          <span />
          <span />
        </div>
      )}

      {notFound && (
        <ErrorPanel title="Session not found" action={<ButtonLink to="/tickets">Back to tickets</ButtonLink>}>
          This workplace session does not exist or belongs to another account.
        </ErrorPanel>
      )}

      {sessionQuery.isError && !notFound && (
        <ErrorPanel title="Could not load session" action={<Button onClick={() => sessionQuery.refetch()}>Try again</Button>}>
          {sessionQuery.error instanceof Error ? sessionQuery.error.message : "The server did not answer."}
        </ErrorPanel>
      )}

      {session && (
        <div className="stack">
          <section className="panel stack-sm" aria-label="Session overview">
            <TitleBlock
              cells={[
                {
                  label: "Task status",
                  value: primaryTask ? formatLabel(primaryTask.status) : "Onboarding pending",
                },
                ...(primaryTask
                  ? [
                      { label: "Priority", value: formatLabel(primaryTask.priority) },
                      { label: "Revisions", value: String(primaryTask.revision_count), mono: true },
                    ]
                  : []),
                ...(latestRequirement
                  ? [{ label: "Requirements", value: `v${latestRequirement.version}`, mono: true }]
                  : []),
                {
                  label: "Repository",
                  value: session.project?.repository ?? session.working_repository ?? "Unknown",
                  mono: true,
                  wide: true,
                },
              ]}
            />

            <Pipeline current={stage} stages={WORKPLACE_PIPELINE_STAGES} />

            <div className="action-row">
              <ButtonLink
                to={`/tickets/${session.scenario_id}/setup`}
                icon={<GitBranch className="icon" aria-hidden="true" />}
              >
                Repository setup
              </ButtonLink>
              <Button
                onClick={() => void refreshSessionState()}
                icon={<RefreshCw className="icon" aria-hidden="true" />}
              >
                Refresh session
              </Button>
            </div>
          </section>

          {!primaryTask && (
            <section className="panel stack-sm" aria-label="Onboarding required">
              <h2 className="t-title">Complete onboarding to unlock submissions</h2>
              <p className="muted t-body-sm">
                This session has not received its assigned task from the Project Manager yet.
              </p>
              {onboardError && <ErrorPanel title="Onboarding failed">{onboardError}</ErrorPanel>}
              <div className="action-row">
                <Button
                  variant="primary"
                  onClick={() => onboardMutation.mutate()}
                  disabled={onboardMutation.isPending || pollingOnboarding}
                  icon={<Play className="icon" aria-hidden="true" />}
                >
                  {onboardMutation.isPending || pollingOnboarding ? "Running onboarding…" : "Start onboarding"}
                </Button>
              </div>
            </section>
          )}

          <div className="workspace-grid">
            <aside className="stack" aria-label="Ticket brief">
              <section className="panel stack-sm">
                <h2 className="t-title">Brief & requirements</h2>
                {latestRequirement ? (
                  <>
                    <div className="stack-sm">
                      <h3 className="context-title">Requirements</h3>
                      <ul className="plain-list">
                        {latestRequirement.content.requirements.map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="stack-sm">
                      <h3 className="context-title">Acceptance criteria</h3>
                      <ul className="plain-list">
                        {latestRequirement.content.acceptance_criteria.map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  </>
                ) : (
                  <p className="muted t-body-sm">No requirements attached to this session yet.</p>
                )}
                {scenarioCtx?.public_test_references && scenarioCtx.public_test_references.length > 0 && (
                  <p className="t-body-sm muted mono">
                    Reference tests: {scenarioCtx.public_test_references.join(", ")}
                  </p>
                )}
              </section>
            </aside>

            <div className="stack">
              <div className="segmented" role="tablist" aria-label="Workspace view">
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === "chat"}
                  onClick={() => setActiveTab("chat")}
                >
                  AI workplace chat
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === "submit"}
                  onClick={() => setActiveTab("submit")}
                >
                  Submit & review feedback
                </button>
              </div>

              {activeTab === "chat" ? (
                <AgentChatPanel sessionId={session.id} taskId={taskId} />
              ) : primaryTask ? (
                <SubmissionPanel
                  sessionId={session.id}
                  taskId={primaryTask.id}
                  taskStatus={primaryTask.status}
                  events={eventsQuery.data}
                  onWorkflowUpdated={refreshSessionState}
                />
              ) : (
                <ErrorPanel title="Task not assigned yet">
                  Complete onboarding above so the Project Manager assigns your task before submitting solutions.
                </ErrorPanel>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
