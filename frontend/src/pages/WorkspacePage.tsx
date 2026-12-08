import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { AgentText } from "../components/AgentText";
import { Button, CheckList, CheckRow, ErrorPanel, Panel, Verdict, type VerdictKind } from "../components/ui";
import { VoiceCall } from "../components/VoiceCall";
import { api } from "../lib/api";
import { useTickets } from "../lib/tickets";
import type { AgentRole, Interview, QAFinding, SessionDetail } from "../types/api";
import { PageHead } from "./PageHead";

const ROLES: { id: AgentRole; label: string }[] = [
  { id: "client", label: "Client" },
  { id: "pm", label: "Project manager" },
  { id: "senior", label: "Senior engineer" },
  { id: "qa", label: "QA" },
];
const REVIEWING = ["submitted", "resubmitted", "under_review"];
const POLL_MS = 3000;

const FINDING_KIND: Record<QAFinding["status"], VerdictKind> = {
  met: "pass",
  partial: "changes",
  not_met: "fail",
  unverified: "pending",
};

function errorText(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

/** The in-app ticket flow: start, talk to the team, submit text or PDF, read the reviews. */
export function WorkspacePage() {
  const { ticketId = "" } = useParams();
  const client = useQueryClient();
  const ticket = useTickets().data?.find((item) => item.id === ticketId);
  const sessions = useQuery({ queryKey: ["sessions"], queryFn: api.listSessions });
  const sessionId = sessions.data?.find((item) => item.scenario_id === ticketId)?.id;

  const start = useMutation({
    mutationFn: () => api.createSession(ticketId),
    onSuccess: () => client.invalidateQueries({ queryKey: ["sessions"] }),
  });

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
      <PageHead title={ticket?.title ?? "Ticket"}>{ticket?.business_context}</PageHead>

      {sessions.isError && <ErrorPanel title="Could not load your work">{errorText(sessions.error)}</ErrorPanel>}
      {sessions.data && !sessionId && (
        <Panel title="Start this ticket">
          <p>The client explains what they need, then your project manager assigns you the task.</p>
          {start.isError && <p role="alert">{errorText(start.error)}</p>}
          <p>
            <Button variant="primary" onClick={() => start.mutate()} disabled={start.isPending}>
              {start.isPending ? "Starting…" : "Start ticket"}
            </Button>
          </p>
        </Panel>
      )}
      {sessionId && <Workspace sessionId={sessionId} />}
    </>
  );
}

function isBusy(detail: SessionDetail | undefined) {
  const task = detail?.tasks[0];
  return !task || REVIEWING.includes(task.status.toLowerCase());
}

function Workspace({ sessionId }: { sessionId: string }) {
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

  if (detail.isError) return <ErrorPanel title="Could not load the ticket">{errorText(detail.error)}</ErrorPanel>;
  if (!detail.data) return <p className="muted">Loading…</p>;

  const task = detail.data.tasks[0];
  const requirement = detail.data.requirements[0];
  const failed = events.data?.find((event) => event.kind !== "chat" && event.status === "failed");
  // Who the learner should be talking to at this stage.
  const suggested: AgentRole | undefined = !submissionId
    ? "client"
    : interview.data?.discussion === "open"
      ? "senior"
      : interview.data?.questions.length && interview.data.passed === null
        ? "qa"
        : undefined;

  return (
    <div className="stack">
      {failed && (
        <ErrorPanel title={`The ${failed.kind} step failed`}>
          The agents could not finish. Check the API key and model, and see logs/worker.log.
        </ErrorPanel>
      )}
      {!task && !failed && (
        <p className="muted" role="status">
          Your team is preparing the task. This takes about 20 seconds.
        </p>
      )}

      {task && (
        <Panel title="Your task">
          <p>
            <strong>{task.title}</strong> · {task.status.replace(/_/g, " ").toLowerCase()}
          </p>
          {requirement && (
            <>
              <p>Done means:</p>
              <ul>
                {requirement.content.acceptance_criteria.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </>
          )}
        </Panel>
      )}

      {task && interview.data && <Understanding state={interview.data} />}
      {task && !submissionId && (
        <p className="muted">
          Before you write code, ask the client what they need and the project manager what is expected.
        </p>
      )}
      {task && (
        <Chat
          sessionId={sessionId}
          taskId={task.id}
          messages={messages.data ?? []}
          submissionId={submissionId}
          interview={REVIEWING.includes(task.status.toLowerCase()) ? interview.data : undefined}
          suggested={suggested}
        />
      )}
      {task && (
        <VoiceCall
          sessionId={sessionId}
          roles={ROLES}
          suggested={suggested}
          ringing={
            REVIEWING.includes(task.status.toLowerCase()) && (suggested === "qa" || suggested === "senior")
              ? { role: suggested, id: `${submissionId}:${suggested}` }
              : undefined
          }
        />
      )}
      {task && <Submit sessionId={sessionId} taskId={task.id} status={task.status.toLowerCase()} />}
      {task?.latest_submission_id && (
        <Results submissionId={task.latest_submission_id} taskId={task.id} reviewing={busy} />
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
  messages,
  suggested,
  submissionId,
  interview,
}: {
  submissionId: string | null | undefined;
  /** Set while this attempt is in review. */
  interview: Interview | undefined;
  sessionId: string;
  taskId: string;
  messages: Awaited<ReturnType<typeof api.listSessionMessages>>;
  /** Who the learner should be talking to at this stage. */
  suggested?: AgentRole;
}) {
  const client = useQueryClient();
  const [role, setRole] = useState<AgentRole>(suggested ?? "senior");
  useEffect(() => {
    if (suggested) setRole(suggested);
  }, [suggested]);
  const [draft, setDraft] = useState("");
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
    onSuccess: () => setDraft(""),
    onSettled: () => client.invalidateQueries({ queryKey: ["messages", sessionId] }),
  });
  const thread = messages.filter((m) => m.agent_role === role);
  const { unread, markSeen } = useUnread(sessionId, messages);
  const sender = ROLES.find((item) => unread.some((m) => m.agent_role === item.id && item.id !== role));
  useEffect(() => {
    markSeen(unread.filter((m) => m.agent_role === role));
  }, [role, unread, markSeen]);

  function open(next: AgentRole) {
    setRole(next);
    document.getElementById("team-chat")?.scrollIntoView({ behavior: "smooth" });
  }

  // QA's questions are answered one message at a time, then sent together to be graded.
  const questions = interview && interview.passed === null ? interview.questions : [];
  const [answers, setAnswers] = useState<{ submission: string; list: string[] }>({ submission: "", list: [] });
  const spoken = interview?.spoken_answers ?? [];
  const typed = answers.submission === submissionId ? answers.list : [];
  const given = [...spoken, ...typed];
  const answering = role === "qa" && questions.length > 0;
  const grade = useMutation({
    mutationFn: (list: string[]) => api.answerInterview(submissionId!, list),
    onSettled: () => {
      for (const key of [["interview", submissionId], ["events", sessionId], ["messages", sessionId]]) {
        client.invalidateQueries({ queryKey: key });
      }
    },
  });
  const finish = useMutation({
    mutationFn: () => api.finishDiscussion(submissionId!),
    onSettled: () => {
      client.invalidateQueries({ queryKey: ["interview", submissionId] });
      client.invalidateQueries({ queryKey: ["events", sessionId] });
    },
  });

  // The history scrolls inside its own box, kept at the newest message.
  const log = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [role, thread.length, given.length]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text) return;
    if (!answering) {
      send.mutate({ role, message: text });
      return;
    }
    const list = [...given.slice(0, questions.length - 1), text];
    setAnswers({ submission: submissionId!, list: list.slice(spoken.length) });
    setDraft("");
    if (list.length === questions.length) grade.mutate(list);
  }

  return (
    <Panel title="Ask your team" id="team-chat">
      <div className="stack-sm">
        <div className="segmented" role="group" aria-label="Who to ask">
          {ROLES.map((item) => (
            <button key={item.id} type="button" aria-pressed={role === item.id} onClick={() => setRole(item.id)}>
              {item.label}
              {item.id !== role && unread.some((m) => m.agent_role === item.id) && (
                <span className="unread-dot">
                  <span className="sr-only">, new message</span>
                </span>
              )}
            </button>
          ))}
        </div>
        <div className="chat-log stack-sm" ref={log}>
        {thread.map((m) => (
          <div className={`chat-line ${m.sender === "user" ? "chat-you" : "chat-ai"}`} key={m.id}>
            <span className="chat-who">{m.sender === "user" ? "You" : ROLES.find((r) => r.id === role)?.label}</span>
            <AgentText>{m.content}</AgentText>
          </div>
        ))}
        {answering &&
          typed.map((answer, i) => (
            <div className="chat-line chat-you" key={i}>
              <span className="chat-who">You · answer {spoken.length + i + 1}</span>
              <span className="prewrap" dir="auto">
                {answer}
              </span>
            </div>
          ))}
        </div>
        {answering && given.length < questions.length && (
          <p role="status">
            <strong>
              Question {given.length + 1} of {questions.length}:
            </strong>{" "}
            {questions[given.length].replace(/`/g, "")}
          </p>
        )}
        {grade.isPending && <p className="muted">QA is reading your answers…</p>}
        {grade.isError && (
          <p role="alert">{errorText(grade.error)} Send your last answer again.</p>
        )}
        {send.isPending && <p className="muted">Thinking…</p>}
        {send.isError && <p role="alert">{errorText(send.error)}</p>}
        <form className="action-row" onSubmit={onSubmit}>
          <input
            className="input grow"
            aria-label={answering ? "Your answer" : "Your message"}
            placeholder={answering ? "Type your answer" : "Type a message"}
            dir="auto"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <Button type="submit" disabled={send.isPending || grade.isPending || !draft.trim()}>
            Send
          </Button>
        </form>
        {role === "senior" && interview?.discussion === "open" && (
          <>
            {finish.isError && <p role="alert">{errorText(finish.error)}</p>}
            <p>
              <Button variant="primary" onClick={() => finish.mutate()} disabled={finish.isPending || send.isPending}>
                Finish discussion and get the verdict
              </Button>
            </p>
          </>
        )}
        {sender && (
          <div className="toast" role="status">
            <span>New message from {sender.label}</span>
            <Button variant="primary" onClick={() => open(sender.id)}>
              Read
            </Button>
          </div>
        )}
      </div>
    </Panel>
  );
}

function Understanding({ state }: { state: Interview }) {
  if (state.passed === null) return null;
  return (
    <Panel title="Your answers to QA">
      <Verdict
        kind={state.passed ? "pass" : "fail"}
        label={`${state.passed ? "Passed" : "Not passed"} · ${state.score}/100`}
      />
      <AgentText>{state.feedback ?? ""}</AgentText>
      {state.passed === false && <p>Revise your code and submit it again.</p>}
      {state.discussion === "open" && <p>Now discuss your approach with the senior engineer in the chat below.</p>}
    </Panel>
  );
}

function Submit({ sessionId, taskId, status }: { sessionId: string; taskId: string; status: string }) {
  const client = useQueryClient();
  const [code, setCode] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const submit = useMutation({
    mutationFn: () => (file ? api.submitPdfSolution(taskId, file) : api.submitTextSolution(taskId, code)),
    onSuccess: () => {
      for (const key of [["session", sessionId], ["events", sessionId], ["tickets"]]) {
        client.invalidateQueries({ queryKey: key });
      }
    },
  });

  if (status === "completed") {
    return (
      <Panel title="Completed">
        <Verdict kind="pass" label="QA passed and the senior engineer approved" />
      </Panel>
    );
  }
  const reviewing = REVIEWING.includes(status);
  return (
    <Panel title="Submit your solution">
      <div className="stack-sm">
        <textarea
          className="input code-input"
          aria-label="Your code and notes"
          placeholder="Paste your code, tests and a short explanation"
          spellCheck={false}
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
        <label>
          Or upload a PDF:{" "}
          <input type="file" accept="application/pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        {submit.isError && <p role="alert">{errorText(submit.error)}</p>}
        <p>
          <Button
            variant="primary"
            onClick={() => submit.mutate()}
            disabled={submit.isPending || reviewing || (!file && !code.trim())}
          >
            {reviewing ? "In review" : "Submit for review"}
          </Button>
        </p>
        {reviewing && <p className="muted">QA checks your code, asks you about it, then you talk with the senior engineer.</p>}
      </div>
    </Panel>
  );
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

  return (
    <>
      {qa.data && (
        <Panel title="QA report">
          <Verdict kind={qa.data.status === "passed" ? "pass" : "fail"} />
          <CheckList label="Acceptance criteria">
            {qa.data.findings.map((f) => (
              <CheckRow key={f.criterion} kind={FINDING_KIND[f.status]} label={f.criterion} detail={f.detail} />
            ))}
          </CheckList>
        </Panel>
      )}
      {review.data && (
        <Panel title="Senior engineer review">
          <Verdict kind={review.data.verdict === "approved" ? "pass" : "changes"} />
          <AgentText>{review.data.findings.reply}</AgentText>
          <ul>
            {review.data.findings.findings?.map((line, i) => (
              <li key={i}>{typeof line === "string" ? line : JSON.stringify(line)}</li>
            ))}
          </ul>
        </Panel>
      )}
      {typeof evaluation.data?.aggregate === "number" && (
        <Panel title="Score">
          <p>
            <strong>{evaluation.data.aggregate}</strong> / 100
          </p>
        </Panel>
      )}
    </>
  );
}
