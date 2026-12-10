import { useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Send, Square } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import Markdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";
import { Button, ErrorPanel, EvidenceRef } from "../ui";
import { api, ApiError } from "../../lib/api";
import { formatEvidenceKind, roleMeta, WORKPLACE_ROLES } from "../../lib/workplace";
import type { AgentResult, AgentRole, ChatMessageItem, EvidenceRef as ApiEvidenceRef } from "../../types/api";

interface ChatEntry {
  id: string;
  sender: "user" | "assistant";
  channel: string;
  content: string;
  createdAt?: string;
  evidence?: ApiEvidenceRef[];
  streaming?: boolean;
}

export function AgentChatPanel({
  sessionId,
  taskId,
}: {
  sessionId: string;
  taskId: string | null;
}) {
  const queryClient = useQueryClient();
  const [activeRole, setActiveRole] = useState<AgentRole>("senior");
  const [draft, setDraft] = useState("");
  const [streamingReply, setStreamingReply] = useState("");
  const [pendingUserText, setPendingUserText] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null);
  const [evidenceByRequest, setEvidenceByRequest] = useState<Record<string, ApiEvidenceRef[]>>({});
  const abortRef = useRef<AbortController | null>(null);
  const roleInfo = roleMeta(activeRole);

  const history = useQuery({
    queryKey: ["session-messages", sessionId, activeRole],
    queryFn: () => api.listSessionMessages(sessionId, activeRole),
    refetchOnWindowFocus: false,
  });

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  function switchRole(nextRole: AgentRole) {
    if (isStreaming) {
      abortRef.current?.abort();
      setIsStreaming(false);
      setStreamingReply("");
      setPendingUserText(null);
    }
    setChatError(null);
    setLastFailedPrompt(null);
    setActiveRole(nextRole);
  }

  async function sendPrompt(messageText: string) {
    const trimmed = messageText.trim();
    if (!trimmed || isStreaming) return;

    const controller = new AbortController();
    abortRef.current = controller;
    const requestId =
      typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
        ? crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`;

    setChatError(null);
    setLastFailedPrompt(null);
    setIsStreaming(true);
    setPendingUserText(trimmed);
    setStreamingReply("");

    let streamFailed = false;
    try {
      await api.streamAgentMessage(
        activeRole,
        {
          request_id: requestId,
          session_id: sessionId,
          conversation_id: sessionId,
          task_id: taskId,
          message: trimmed,
          channel: "text",
        },
        {
          onDelta: (delta) => {
            setStreamingReply((prev) => prev + delta);
          },
          onFinal: (result: AgentResult) => {
            if (result.evidence_references?.length) {
              setEvidenceByRequest((prev) => ({
                ...prev,
                [result.request_id]: result.evidence_references,
              }));
            }
          },
          onError: (errCode) => {
            streamFailed = true;
            setChatError(`The ${roleInfo.label} could not complete this request (${errCode}).`);
            setLastFailedPrompt(trimmed);
          },
        },
        controller.signal,
      );
      if (!streamFailed) {
        setDraft("");
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        setChatError("Response cancelled. Refreshing persisted conversation history.");
      } else {
        const message =
          err instanceof ApiError || err instanceof Error
            ? err.message
            : "Connection failed before the response finished.";
        setChatError(message);
        setLastFailedPrompt(trimmed);
      }
    } finally {
      abortRef.current = null;
      setIsStreaming(false);
      setPendingUserText(null);
      setStreamingReply("");
      await queryClient.invalidateQueries({ queryKey: ["session-messages", sessionId, activeRole] });
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void sendPrompt(draft);
  }

  const persistedEntries: ChatEntry[] = (history.data ?? []).map((item: ChatMessageItem) => ({
    id: item.id,
    sender: item.sender,
    channel: item.channel,
    content: item.content,
    createdAt: item.created_at,
    evidence:
      item.sender === "assistant"
        ? (evidenceByRequest[item.request_id] ?? item.evidence_references)
        : undefined,
  }));

  const entries: ChatEntry[] = [...persistedEntries];
  if (pendingUserText) {
    entries.push({
      id: "pending-user",
      sender: "user",
      channel: "text",
      content: pendingUserText,
    });
  }
  if (isStreaming) {
    entries.push({
      id: "streaming-assistant",
      sender: "assistant",
      channel: "text",
      content: streamingReply || "Thinking…",
      streaming: true,
    });
  }

  return (
    <section className="panel chat-panel" aria-labelledby="chat-heading">
      <div className="section-row">
        <div>
          <h2 id="chat-heading" className="t-title">
            AI workplace chat
          </h2>
          <p className="muted t-body-sm">{roleInfo.boundary}</p>
        </div>
        <Button
          onClick={() => history.refetch()}
          disabled={history.isFetching || isStreaming}
          icon={<RefreshCw className="icon" aria-hidden="true" />}
        >
          Refresh
        </Button>
      </div>

      <div className="role-tabs" role="tablist" aria-label="AI workplace roles">
        {WORKPLACE_ROLES.map((item) => {
          const selected = item.role === activeRole;
          return (
            <button
              key={item.role}
              type="button"
              role="tab"
              aria-selected={selected}
              className={`role-tab ${selected ? "role-tab-active" : ""}`}
              onClick={() => switchRole(item.role)}
            >
              <span className={`avatar role-${item.role}`} aria-hidden="true">
                {item.initial}
              </span>
              <span className="role-tab-label">{item.label}</span>
            </button>
          );
        })}
      </div>

      {history.isError && (
        <ErrorPanel title="Could not load conversation" action={<Button onClick={() => history.refetch()}>Try again</Button>}>
          {history.error instanceof Error ? history.error.message : "The server did not return chat history."}
        </ErrorPanel>
      )}

      <div className="chat-log" aria-live="polite">
        {history.isPending && <p className="muted t-body-sm">Loading conversation…</p>}
        {!history.isPending && entries.length === 0 && (
          <p className="muted t-body-sm">
            No messages with the {roleInfo.label} yet. Ask a question about the ticket, requirements, or codebase.
          </p>
        )}
        {entries.map((entry) => (
          <article key={entry.id} className={`chat-msg chat-msg-${entry.sender}`}>
            <header className="chat-msg-head">
              <span className="chat-msg-who">
                {entry.sender === "user" ? "You" : roleInfo.label}
              </span>
              <span className="mono muted t-body-sm">
                {entry.streaming ? "streaming" : entry.channel}
              </span>
            </header>
            <div className="chat-msg-body">
              <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>
                {entry.content}
              </Markdown>
            </div>
            {entry.evidence && entry.evidence.length > 0 && (
              <div className="chat-evidence">
                {entry.evidence.map((ev, idx) => (
                  <EvidenceRef
                    key={`${ev.kind}-${ev.reference}-${idx}`}
                    type={formatEvidenceKind(ev.kind)}
                    reference={ev.commit_sha ? `${ev.reference} @ ${ev.commit_sha.slice(0, 7)}` : ev.reference}
                  />
                ))}
              </div>
            )}
          </article>
        ))}
      </div>

      {chatError && (
        <ErrorPanel
          title="Message failed"
          action={
            lastFailedPrompt ? (
              <Button onClick={() => void sendPrompt(lastFailedPrompt)} disabled={isStreaming}>
                Retry
              </Button>
            ) : undefined
          }
        >
          {chatError}
        </ErrorPanel>
      )}

      <form className="chat-form" onSubmit={onSubmit}>
        <label className="field-label" htmlFor="chat-message-input">
          Message {roleInfo.label}
        </label>
        <textarea
          id="chat-message-input"
          className="input textarea"
          rows={3}
          placeholder={`Ask the ${roleInfo.label} about requirements, edge cases, or feedback…`}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          disabled={isStreaming}
          maxLength={16000}
        />
        <div className="action-row">
          <Button
            type="submit"
            variant="primary"
            disabled={isStreaming || !draft.trim()}
            icon={<Send className="icon" aria-hidden="true" />}
          >
            {isStreaming ? "Streaming…" : "Send message"}
          </Button>
          {isStreaming && (
            <Button
              type="button"
              onClick={() => abortRef.current?.abort()}
              icon={<Square className="icon" aria-hidden="true" />}
            >
              Cancel
            </Button>
          )}
        </div>
      </form>
    </section>
  );
}
