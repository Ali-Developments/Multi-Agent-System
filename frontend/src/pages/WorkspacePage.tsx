import * as Dialog from "@radix-ui/react-dialog";
import * as Tabs from "@radix-ui/react-tabs";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowUp, PanelRight, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import TextareaAutosize from "react-textarea-autosize";
import { Link, useParams } from "react-router-dom";
import { AgentText } from "../components/AgentText";
import { Button, CheckList, CheckRow, ErrorPanel, TicketStatusText, Verdict, type VerdictKind } from "../components/ui";
import { Splash } from "../components/ui/Splash";
import { Tooltip } from "../components/ui/Tooltip";
import { VoiceCall } from "../components/VoiceCall";
import { api, MAX_PDF_SIZE_BYTES, MAX_TEXT_SUBMISSION_LENGTH } from "../lib/api";
import { notify } from "../lib/notify";
import { playSound } from "../lib/sound";
import { useTickets } from "../lib/tickets";
import { useAutoTour } from "../lib/tour";
import { useMediaQuery } from "../lib/useMediaQuery";
import type { AgentRole, Interview, QAFinding, SessionDetail } from "../types/api";
import type { Ticket } from "../types/tickets";

const ROLES: { id: AgentRole; label: string }[] = [
  { id: "client", label: "Client" },
  { id: "pm", label: "Project manager" },
  { id: "senior", label: "Senior engineer" },
  { id: "qa", label: "QA" },
];
const SUGGESTIONS: Record<AgentRole, string[]> = {
  client: ["What problem are you trying to solve?", "Who will use this feature?", "What does done look like for you?"],
  pm: ["What is expected of me on this ticket?", "How long should this take?", "What should I do first?"],
  senior: ["Can I get a hint on where to start?", "Which files should I read first?", "Is my approach reasonable?"],
  qa: ["How will my solution be tested?", "What edge cases should I cover?", "What do you check before a pass?"],
};
const REVIEWING = ["submitted", "resubmitted", "under_review"];
const POLL_MS = 3000;
const STAGES = ["Brief", "Submit", "QA", "Review"];

const FINDING_KIND: Record<QAFinding["status"], VerdictKind> = {
  met: "pass",
  partial: "changes",
  not_met: "fail",
  unverified: "pending",
};

function errorText(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

function roleLabel(role: AgentRole) {
  return ROLES.find((item) => item.id === role)?.label ?? role;
}

/** The in-app ticket flow: start, talk to the team, submit text or PDF, read the reviews. */
export function WorkspacePage() {
  const { ticketId = "" } = useParams();
  const client = useQueryClient();
  const ticket = useTickets().data?.find((item) => item.id === ticketId);
  const sessions = useQuery({ queryKey: ["sessions"], queryFn: api.listSessions });
  const sessionId = sessions.data?.find((item) => item.scenario_id === ticketId)?.id;
  const startingRef = useRef(false);

  const start = useMutation({
    mutationFn: () => api.createSession(ticketId),
    onSuccess: () => client.invalidateQueries({ queryKey: ["sessions"] }),
    onError: (error) => notify.error(errorText(error)),
    onSettled: () => {
      startingRef.current = false;
    },
  });

  function onStartClick() {
    if (startingRef.current || start.isPending) return;
    startingRef.current = true;
    start.mutate();
  }

  if (sessionId) return <Workspace sessionId={sessionId} ticket={ticket} />;

  return (
    <div className="ws">
      <div className="ws-start">
        {sessions.isError ? (
          <ErrorPanel title="Could not load your work">{errorText(sessions.error)}</ErrorPanel>
        ) : sessions.data ? (
          <div className="ws-start-card">
            <Link to="/tickets" className="text-link">
              Back to tickets
            </Link>
            {ticket?.key && <span className="ticket-key mono">{ticket.key}</span>}
            <h1>{ticket?.title ?? "Start this ticket"}</h1>
            {ticket?.business_context && <p className="muted">{ticket.business_context}</p>}
            <p>The client explains what they need, then your project manager assigns you the task.</p>
            <Button variant="primary" onClick={onStartClick} disabled={start.isPending}>
              {start.isPending ? "Starting…" : "Start ticket"}
            </Button>
          </div>
        ) : (
          <Splash label="Loading" />
        )}
      </div>
    </div>
  );
}

function isBusy(detail: SessionDetail | undefined) {
  const task = detail?.tasks[0];
  return !task || REVIEWING.includes(task.status.toLowerCase());
}

/** Which of the four stages the learner is in. 4 means all done. */
function stageOf(status: string, submissionId: string | null | undefined, interview: Interview | undefined) {
  if (status === "completed") return 4;
  if (!submissionId || interview?.passed === false) return 1;
  if (interview?.discussion === "open" || interview?.passed === true) return 3;
  return 2;
}

function Workspace({ sessionId, ticket }: { sessionId: string; ticket: Ticket | undefined }) {
  const wide = useMediaQuery("(min-width: 1200px)");
  const [sideOpen, setSideOpen] = useState<boolean | null>(null);
  const sideShown = sideOpen ?? wide;

  // The task status changes before the project manager's summary is saved, so also wait for the job to finish.
  const events = useQuery({
    queryKey: ["events", sessionId],
    queryFn: () => api.listSessionEvents(sessionId),
    refetchInterval: (query) =>
      query.state.data?.some((e) => e.kind !== "chat" && (e.status === "pending" || e.status === "running"))
        ? POLL_MS
        : false,
  });
  const working = events.data?.some((e) => e.kind !== "chat" && (e.status === "pending" || e.status === "running"));
  const detail = useQuery({
    queryKey: ["session", sessionId],
    queryFn: () => api.getSessionDetail(sessionId),
    refetchInterval: (query) => (working || isBusy(query.state.data) ? POLL_MS : false),
  });
  const busy = working || isBusy(detail.data);
  const messages = useQuery({
    queryKey: ["messages", sessionId],
    queryFn: () => api.listSessionMessages(sessionId),
    refetchInterval: busy ? POLL_MS : false,
  });
  // One last read when the job finishes, so nothing written at the very end is missed.
  const client = useQueryClient();
  useEffect(() => {
    if (working === false) {
      client.invalidateQueries({ queryKey: ["messages", sessionId] });
      client.invalidateQueries({ queryKey: ["session", sessionId] });
    }
  }, [working, client, sessionId]);

  const submissionId = detail.data?.tasks[0]?.latest_submission_id;
  const interview = useQuery({
    queryKey: ["interview", submissionId],
    queryFn: () => api.getInterview(submissionId!),
    enabled: Boolean(submissionId),
    refetchInterval: busy ? POLL_MS : false,
  });

  const taskStatus = detail.data?.tasks[0]?.status.toLowerCase();
  const previousStatus = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (taskStatus === "completed" && previousStatus.current && previousStatus.current !== "completed") {
      notify.complete("Ticket completed. Nice work.");
    }
    previousStatus.current = taskStatus;
  }, [taskStatus]);

  const failed = events.data?.find((event) => event.kind !== "chat" && event.status === "failed");
  const failedKind = failed?.kind;
  useEffect(() => {
    if (failedKind) notify.error(`The ${failedKind} step failed.`);
  }, [failedKind]);

  if (detail.isError) {
    return (
      <div className="ws-start">
        <ErrorPanel title="Could not load the ticket">{errorText(detail.error)}</ErrorPanel>
      </div>
    );
  }
  if (!detail.data) {
    return (
      <div className="ws-start">
        <Splash label="Loading your ticket" />
      </div>
    );
  }

  const task = detail.data.tasks[0];
  const requirement = detail.data.requirements[0];
  // Who the learner should be talking to at this stage.
  const suggested: AgentRole | undefined = !submissionId
    ? "client"
    : interview.data?.discussion === "open"
      ? "senior"
      : interview.data?.questions.length && interview.data.passed === null
        ? "qa"
        : undefined;

  if (!task) {
    return (
      <div className="ws-start">
        <div className="ws-start-card">
          {failed ? (
            <ErrorPanel title={`The ${failed.kind} step failed`}>
              The agents could not finish. Check the API key and model, and see logs/worker.log.
            </ErrorPanel>
          ) : (
            <>
              <span className="typing" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
              <h1>Your team is preparing the task</h1>
              <p className="muted" role="status">
                This takes about 20 seconds.
              </p>
            </>
          )}
        </div>
      </div>
    );
  }

  const reviewing = REVIEWING.includes(task.status.toLowerCase());
  const panel = (
    <TaskPanel
      sessionId={sessionId}
      task={task}
      criteria={requirement?.content.acceptance_criteria ?? []}
      interview={interview.data}
      stage={stageOf(task.status.toLowerCase(), submissionId, interview.data)}
      busy={Boolean(busy)}
      onClose={() => setSideOpen(false)}
    />
  );

  return (
    <div className="ws">
      <Chat
        sessionId={sessionId}
        taskId={task.id}
        ticket={ticket}
        title={task.title}
        messages={messages.data ?? []}
        loaded={messages.isSuccess}
        submissionId={submissionId}
        interview={reviewing ? interview.data : undefined}
        suggested={suggested}
        sideShown={sideShown}
        onToggleSide={() => setSideOpen(!sideShown)}
        voice={
          <VoiceCall
            sessionId={sessionId}
            roles={ROLES}
            suggested={suggested}
            ringing={
              reviewing && (suggested === "qa" || suggested === "senior")
                ? { role: suggested, id: `${submissionId}:${suggested}` }
                : undefined
            }
          />
        }
      />
      {wide ? (
        sideShown && <aside className="ws-side" aria-label="Task">{panel}</aside>
      ) : (
        // Below 1200px the task panel is a Radix dialog sheet: focus trap, Escape to close, click outside to dismiss.
        <Dialog.Root open={sideShown} onOpenChange={setSideOpen}>
          <Dialog.Portal>
            <Dialog.Overlay className="scrim" />
            <Dialog.Content className="ws-side ws-sheet" aria-describedby={undefined}>
              <Dialog.Title className="sr-only">Task</Dialog.Title>
              {panel}
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>
      )}
    </div>
  );
}

/** Agent messages the learner has not opened yet, remembered in this browser. */
function useUnread(sessionId: string, messages: Awaited<ReturnType<typeof api.listSessionMessages>>) {
  const key = `seen-messages:${sessionId}`;
  const [seen, setSeen] = useState<string[]>(() => {
    try {
      return JSON.parse(localStorage.getItem(key) ?? "[]");
    } catch {
      return [];
    }
  });
  const unread = useMemo(
    () => messages.filter((m) => m.sender === "assistant" && !seen.includes(m.id)),
    [messages, seen],
  );
  const markSeen = useCallback(
    (read: { id: string }[]) => {
      if (!read.length) return;
      setSeen((current) => {
        const next = [...current, ...read.map((m) => m.id)];
        try {
          localStorage.setItem(key, JSON.stringify(next));
        } catch {
          // The dot just comes back after a reload.
        }
        return next;
      });
    },
    [key],
  );
  return { unread, markSeen };
}

function Chat({
  sessionId,
  taskId,
  ticket,
  title,
  messages,
  loaded,
  suggested,
  submissionId,
  interview,
  sideShown,
  onToggleSide,
  voice,
}: {
  submissionId: string | null | undefined;
  /** Set while this attempt is in review. */
  interview: Interview | undefined;
  sessionId: string;
  taskId: string;
  ticket: Ticket | undefined;
  title: string;
  messages: Awaited<ReturnType<typeof api.listSessionMessages>>;
  loaded: boolean;
  /** Who the learner should be talking to at this stage. */
  suggested?: AgentRole;
  sideShown: boolean;
  onToggleSide: () => void;
  voice: ReactNode;
}) {
  const client = useQueryClient();
  useAutoTour("workspace", loaded);
  const [role, setRole] = useState<AgentRole>(suggested ?? "senior");
  useEffect(() => {
    if (suggested) setRole(suggested);
  }, [suggested]);
  const [draft, setDraft] = useState("");
  // Shown at once, then replaced by the saved message when the history reloads.
  const [pending, setPending] = useState<{ role: AgentRole; text: string } | null>(null);
  const send = useMutation({
    mutationFn: async (input: { role: AgentRole; message: string }) => {
      const result = await api.chatWithAgent(input.role, {
        session_id: sessionId,
        conversation_id: sessionId,
        task_id: taskId,
        message: input.message,
      });
      if (result.status !== "success") throw new Error("The agent could not answer. Send it again.");
      return result;
    },
    onError: (error, input) => {
      setDraft((current) => current || input.message);
      notify.error(errorText(error));
    },
    onSettled: async () => {
      await client.invalidateQueries({ queryKey: ["messages", sessionId] });
      setPending(null);
    },
  });
  const thread = messages.filter((m) => m.agent_role === role);
  const { unread, markSeen } = useUnread(sessionId, messages);
  useEffect(() => {
    markSeen(unread.filter((m) => m.agent_role === role));
  }, [role, unread, markSeen]);

  // A sound for every reply, and a toast when it comes from someone you are not looking at.
  const announced = useRef<Set<string> | null>(null);
  useEffect(() => {
    if (!loaded) return;
    if (announced.current === null) {
      announced.current = new Set(messages.map((m) => m.id));
      return;
    }
    const known = announced.current;
    const fresh = messages.filter((m) => m.sender === "assistant" && !known.has(m.id));
    if (!fresh.length) return;
    fresh.forEach((m) => known.add(m.id));
    const other = fresh.find((m) => m.agent_role !== role);
    if (other) notify.message(roleLabel(other.agent_role), () => setRole(other.agent_role));
    else playSound("receive");
  }, [messages, loaded, role]);

  // QA's questions are answered one message at a time, then sent together to be graded.
  const questions = interview && interview.passed === null ? interview.questions : [];
  const [answers, setAnswers] = useState<{ submission: string; list: string[] }>({ submission: "", list: [] });
  const spoken = interview?.spoken_answers ?? [];
  const typed = answers.submission === submissionId ? answers.list : [];
  const given = [...spoken, ...typed];
  const answering = role === "qa" && questions.length > 0;
  const grade = useMutation({
    mutationFn: (list: string[]) => api.answerInterview(submissionId!, list),
    onSuccess: (result) => (result.passed ? notify.success("You passed QA.") : notify.warning("QA wants you to revise.")),
    onError: (error) => notify.error(`${errorText(error)} Send your last answer again.`),
    onSettled: () => {
      for (const key of [["interview", submissionId], ["events", sessionId], ["messages", sessionId]]) {
        client.invalidateQueries({ queryKey: key });
      }
    },
  });
  const finish = useMutation({
    mutationFn: () => api.finishDiscussion(submissionId!),
    onSuccess: () => playSound("success"),
    onError: (error) => notify.error(errorText(error)),
    onSettled: () => {
      client.invalidateQueries({ queryKey: ["interview", submissionId] });
      client.invalidateQueries({ queryKey: ["events", sessionId] });
    },
  });

  // Replies that arrive after the page has loaded are revealed progressively; history is shown at once.
  const renderedIds = useRef<Set<string> | null>(null);
  const isNewReply = (id: string) => loaded && renderedIds.current !== null && !renderedIds.current.has(id);
  useEffect(() => {
    if (!loaded) return;
    renderedIds.current ??= new Set();
    for (const m of messages) renderedIds.current.add(m.id);
  }, [messages, loaded]);

  // The history scrolls inside its own box. It follows new content while you are at the bottom,
  // and stays put if you have scrolled up to read.
  const log = useRef<HTMLDivElement>(null);
  const column = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);
  useEffect(() => {
    const box = log.current;
    if (!box) return;
    const onScroll = () => {
      pinned.current = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    };
    box.addEventListener("scroll", onScroll, { passive: true });
    return () => box.removeEventListener("scroll", onScroll);
  }, []);
  useEffect(() => {
    const box = log.current;
    const content = column.current;
    if (!box || !content) return;
    const follow = new ResizeObserver(() => {
      if (pinned.current) box.scrollTo({ top: box.scrollHeight });
    });
    follow.observe(content);
    return () => follow.disconnect();
  }, []);
  // Your own message, or a new conversation, always jumps to the bottom.
  useEffect(() => {
    pinned.current = true;
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [role, pending]);

  function submitText(text: string) {
    const value = text.trim();
    if (!value || send.isPending || grade.isPending) return;
    playSound("send");
    if (!answering) {
      setDraft("");
      setPending({ role, text: value });
      send.mutate({ role, message: value });
      return;
    }
    const list = [...given.slice(0, questions.length - 1), value];
    setAnswers({ submission: submissionId!, list: list.slice(spoken.length) });
    setDraft("");
    if (list.length === questions.length) grade.mutate(list);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    submitText(draft);
  }
  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submitText(draft);
    }
  }

  const label = roleLabel(role);
  const showPending = pending?.role === role ? pending : null;
  const empty = thread.length === 0 && !showPending && typed.length === 0;
  const thinking = (send.isPending && pending?.role === role) || (grade.isPending && role === "qa");
  const canSend = Boolean(draft.trim()) && !send.isPending && !grade.isPending;

  return (
    <Tabs.Root className="ws-chat" value={role} onValueChange={(next) => setRole(next as AgentRole)}>
      <header className="ws-head">
        <Tooltip label="Back to tickets" side="bottom">
          <Link to="/tickets" className="icon-button" aria-label="Back to tickets">
            <ArrowLeft className="icon" aria-hidden="true" />
          </Link>
        </Tooltip>
        <div className="ws-title">
          <strong>{title}</strong>
          <span>
            {ticket?.key && <span className="mono">{ticket.key} · </span>}
            {ticket ? <TicketStatusText status={ticket.status} /> : null}
          </span>
        </div>
        <div className="ws-tools">
          {voice}
          <Tooltip label={sideShown ? "Hide task" : "Show task"} side="bottom">
            <button
              type="button"
              className="icon-button"
              aria-label={sideShown ? "Hide task panel" : "Show task panel"}
              aria-pressed={sideShown}
              data-tour="task-toggle"
              onClick={onToggleSide}
            >
              <PanelRight className="icon" aria-hidden="true" />
            </button>
          </Tooltip>
        </div>
      </header>

      <Tabs.List className="roles" aria-label="Who to ask" data-tour="roles">
        {ROLES.map((item) => (
          <Tabs.Trigger key={item.id} value={item.id} className={`role-tab role-${item.id}`}>
            <span className="avatar" aria-hidden="true">
              {item.label.charAt(0)}
            </span>
            {item.label}
            {item.id !== role && unread.some((m) => m.agent_role === item.id) && (
              <span className="unread-dot">
                <span className="sr-only">, new message</span>
              </span>
            )}
          </Tabs.Trigger>
        ))}
      </Tabs.List>

      <Tabs.Content value={role} className="chat-scroll" ref={log} tabIndex={-1}>
        <div className="chat-col" ref={column} role="log" aria-live="polite" aria-label={`Conversation with ${label}`}>
          {empty && (
            <div className={`chat-empty role-${role}`}>
              <span className="avatar" aria-hidden="true">
                {label.charAt(0)}
              </span>
              <h2>{role === "client" && !submissionId ? "Ask the client what they need" : `Ask the ${label.toLowerCase()}`}</h2>
              <div className="chips">
                {SUGGESTIONS[role].map((text) => (
                  <button key={text} type="button" className="chip" disabled={send.isPending} onClick={() => submitText(text)}>
                    {text}
                  </button>
                ))}
              </div>
            </div>
          )}

          {thread.map((m) =>
            m.sender === "user" ? (
              <article className="msg msg-user" key={m.id} aria-label="You">
                <div className="msg-bubble" dir="auto">
                  {m.content}
                </div>
              </article>
            ) : (
              <article className={`msg msg-ai role-${role}`} key={m.id} aria-label={label}>
                <span className="avatar" aria-hidden="true">
                  {label.charAt(0)}
                </span>
                <div className="msg-body">
                  <span className="msg-name">{label}</span>
                  <AgentText reveal={isNewReply(m.id)}>{m.content}</AgentText>
                </div>
              </article>
            ),
          )}

          {showPending && (
            <article className="msg msg-user" aria-label="You">
              <div className="msg-bubble" dir="auto">
                {showPending.text}
              </div>
            </article>
          )}
          {answering &&
            typed.map((answer, i) => (
              <article className="msg msg-user" key={i} aria-label={`You, answer ${spoken.length + i + 1}`}>
                <div className="msg-bubble" dir="auto">
                  {answer}
                </div>
              </article>
            ))}
          {thinking && (
            <article className={`msg msg-ai role-${role}`} aria-label={`${label} is typing`}>
              <span className="avatar" aria-hidden="true">
                {label.charAt(0)}
              </span>
              <div className="msg-body">
                <span className="msg-name">{grade.isPending ? "QA is reading your answers" : label}</span>
                <span className="typing" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </span>
              </div>
            </article>
          )}
        </div>
      </Tabs.Content>

      <div className="composer-wrap">
        <div className="composer-inner">
          {answering && given.length < questions.length && (
            <div className="question-card" role="status">
              <strong>
                Question {given.length + 1} of {questions.length}
              </strong>
              {questions[given.length].replace(/`/g, "")}
            </div>
          )}
          {role === "senior" && interview?.discussion === "open" && (
            <Button variant="primary" className="btn-sm" onClick={() => finish.mutate()} disabled={finish.isPending || send.isPending}>
              Finish discussion and get the verdict
            </Button>
          )}
          <form className="composer" onSubmit={onSubmit} data-tour="composer">
            <TextareaAutosize
              aria-label={answering ? "Your answer" : `Message the ${label.toLowerCase()}`}
              placeholder={answering ? "Type your answer" : `Message the ${label.toLowerCase()}`}
              dir="auto"
              minRows={1}
              maxRows={8}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKeyDown}
            />
            <Tooltip label="Send">
              <button type="submit" className="send" aria-label="Send message" disabled={!canSend}>
                <ArrowUp className="icon" aria-hidden="true" />
              </button>
            </Tooltip>
          </form>
          <p className="composer-hint">Enter to send · Shift + Enter for a new line</p>
        </div>
      </div>
    </Tabs.Root>
  );
}

function TaskPanel({
  sessionId,
  task,
  criteria,
  interview,
  stage,
  busy,
  onClose,
}: {
  sessionId: string;
  task: SessionDetail["tasks"][number];
  criteria: string[];
  interview: Interview | undefined;
  stage: number;
  busy: boolean;
  onClose: () => void;
}) {
  const status = task.status.replace(/_/g, " ").toLowerCase();
  return (
    <>
      <div className="ws-side-head">
        <span>Task</span>
        <button type="button" className="icon-button" aria-label="Close task panel" onClick={onClose}>
          <X className="icon" aria-hidden="true" />
        </button>
      </div>

      <section className="side-block" aria-labelledby="task-title">
        <h3 id="task-title">Your task</h3>
        <p className="side-task-title">{task.title}</p>
        <p className="muted t-body-sm">{status.charAt(0).toUpperCase() + status.slice(1)}</p>
        <ol className="progress" aria-label="Progress">
          {STAGES.map((name, index) => (
            <li
              key={name}
              data-state={index < stage ? "done" : index === stage ? "current" : "pending"}
              aria-current={index === stage ? "step" : undefined}
            >
              {name}
            </li>
          ))}
        </ol>
      </section>

      {criteria.length > 0 && (
        <section className="side-block" aria-labelledby="criteria-title">
          <h3 id="criteria-title">Done means</h3>
          <ul className="criteria">
            {criteria.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </section>
      )}

      {interview && <Understanding state={interview} />}
      <Submit sessionId={sessionId} taskId={task.id} status={task.status.toLowerCase()} />
      {task.latest_submission_id && <Results submissionId={task.latest_submission_id} taskId={task.id} reviewing={busy} />}
    </>
  );
}

function Understanding({ state }: { state: Interview }) {
  if (state.passed === null) return null;
  return (
    <section className="side-block" aria-labelledby="answers-title">
      <h3 id="answers-title">Your answers to QA</h3>
      <Verdict
        kind={state.passed ? "pass" : "fail"}
        label={`${state.passed ? "Passed" : "Not passed"} · ${state.score}/100`}
      />
      <AgentText>{state.feedback ?? ""}</AgentText>
      {state.passed === false && <p className="t-body-sm">Revise your code and submit it again.</p>}
      {state.discussion === "open" && <p className="t-body-sm">Now discuss your approach with the senior engineer in the chat.</p>}
    </section>
  );
}

function Submit({ sessionId, taskId, status }: { sessionId: string; taskId: string; status: string }) {
  const client = useQueryClient();
  const [code, setCode] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const submit = useMutation({
    mutationFn: async () => {
      if (file) {
        const isPdfName = file.name.toLowerCase().endsWith(".pdf");
        const allowedMime = !file.type || ["application/pdf", "application/x-pdf", "application/octet-stream"].includes(file.type.toLowerCase());
        if (!isPdfName || !allowedMime) {
          throw new Error("Uploaded file must be a valid .pdf document.");
        }
        if (file.size <= 0) {
          throw new Error("Uploaded PDF file is empty.");
        }
        if (file.size > MAX_PDF_SIZE_BYTES) {
          throw new Error(`Uploaded PDF exceeds maximum size limit of ${Math.round(MAX_PDF_SIZE_BYTES / (1024 * 1024))} MB.`);
        }
        return api.submitPdfSolution(taskId, file);
      }
      const trimmed = code.trim();
      if (!trimmed) {
        throw new Error("Text submission cannot be empty.");
      }
      if (trimmed.length > MAX_TEXT_SUBMISSION_LENGTH) {
        throw new Error(`Text submission exceeds maximum length of ${MAX_TEXT_SUBMISSION_LENGTH.toLocaleString()} characters.`);
      }
      return api.submitTextSolution(taskId, trimmed);
    },
    onSuccess: () => {
      playSound("send");
      notify.success("Submitted. QA is on it.");
      for (const key of [["session", sessionId], ["events", sessionId], ["tickets"]]) {
        client.invalidateQueries({ queryKey: key });
      }
    },
    onError: (error) => notify.error(errorText(error)),
  });

  if (status === "completed") {
    return (
      <section className="side-block" aria-labelledby="done-title">
        <h3 id="done-title">Completed</h3>
        <Verdict kind="pass" label="QA passed and the senior engineer approved" />
      </section>
    );
  }
  const reviewing = REVIEWING.includes(status);
  return (
    <section className="side-block" aria-labelledby="submit-title" data-tour="submit">
      <h3 id="submit-title">Submit your solution</h3>
      <textarea
        className="input code-input"
        aria-label="Your code and notes"
        placeholder="Paste your code, tests and a short explanation"
        spellCheck={false}
        value={code}
        onChange={(e) => setCode(e.target.value)}
      />
      <label className="file-pick">
        Or upload a PDF
        <input type="file" accept="application/pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </label>
      <Button
        variant="primary"
        onClick={() => submit.mutate()}
        disabled={submit.isPending || reviewing || (!file && !code.trim())}
      >
        {reviewing ? "In review" : submit.isPending ? "Submitting…" : "Submit for review"}
      </Button>
      {reviewing && <p className="muted t-body-sm">QA checks your code, asks you about it, then you talk with the senior engineer.</p>}
    </section>
  );
}

/** Plays a sound the first time a result appears after the page has loaded. */
function useResultSound(id: string | undefined, fetched: boolean, kind: VerdictKind | undefined) {
  const seen = useRef<string | null | undefined>(undefined);
  useEffect(() => {
    if (!fetched) return;
    if (seen.current === undefined) {
      seen.current = id ?? null;
      return;
    }
    if (id && id !== seen.current) {
      seen.current = id;
      playSound(kind === "pass" ? "success" : "warning");
    }
  }, [id, fetched, kind]);
}

function Results({ submissionId, taskId, reviewing }: { submissionId: string; taskId: string; reviewing: boolean }) {
  // These return 404 until that step has run, so keep asking while the review is in progress.
  const poll = { retry: false, refetchInterval: reviewing ? POLL_MS : (false as const) };
  const qa = useQuery({ queryKey: ["qa", submissionId], queryFn: () => api.getSubmissionQA(submissionId), ...poll });
  const review = useQuery({
    queryKey: ["review", submissionId],
    queryFn: () => api.getSubmissionReview(submissionId),
    ...poll,
  });
  const evaluation = useQuery({
    queryKey: ["evaluation", taskId, submissionId, reviewing],
    queryFn: () => api.getTaskEvaluation(taskId),
    enabled: !reviewing,
    retry: false,
  });
  useResultSound(qa.data?.id, qa.isFetched, qa.data ? (qa.data.status === "passed" ? "pass" : "fail") : undefined);
  useResultSound(review.data?.id, review.isFetched, review.data ? (review.data.verdict === "approved" ? "pass" : "changes") : undefined);

  return (
    <>
      {qa.data && (
        <section className="side-block" aria-labelledby="qa-title">
          <h3 id="qa-title">QA report</h3>
          <Verdict kind={qa.data.status === "passed" ? "pass" : "fail"} />
          <CheckList label="Acceptance criteria">
            {qa.data.findings.map((f) => (
              <CheckRow key={f.criterion} kind={FINDING_KIND[f.status]} label={f.criterion} detail={f.detail} />
            ))}
          </CheckList>
        </section>
      )}
      {review.data && (
        <section className="side-block" aria-labelledby="review-title">
          <h3 id="review-title">Senior engineer review</h3>
          <Verdict kind={review.data.verdict === "approved" ? "pass" : "changes"} />
          <AgentText>{review.data.findings.reply}</AgentText>
          <ul className="criteria">
            {review.data.findings.findings?.map((line, i) => (
              <li key={i}>{typeof line === "string" ? line : JSON.stringify(line)}</li>
            ))}
          </ul>
        </section>
      )}
      {typeof evaluation.data?.aggregate === "number" && (
        <section className="side-block" aria-labelledby="score-title">
          <h3 id="score-title">Score</h3>
          <p>
            <strong className="score-big">{evaluation.data.aggregate}</strong> / 100
          </p>
        </section>
      )}
    </>
  );
}
