import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, RefreshCw, Send, Upload } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Button, CheckList, CheckRow, EmptyPanel, ErrorPanel, EvidenceRef, TitleBlock, Verdict } from "../ui";
import { api, ApiError, MAX_TEXT_SUBMISSION_LENGTH } from "../../lib/api";
import {
  formatBytes,
  formatEvidenceKind,
  formatLabel,
  latestSubmissionEvent,
  qaStatusToVerdict,
  validatePdfFile,
  validateTextSubmission,
} from "../../lib/workplace";
import type { ChatMessageItem, RubricCategoryScore, SessionEventItem, SubmissionItem } from "../../types/api";

function is404(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

export function SubmissionPanel({
  sessionId,
  taskId,
  taskStatus,
  events,
  onWorkflowUpdated,
}: {
  sessionId: string;
  taskId: string;
  taskStatus: string;
  events: SessionEventItem[] | undefined;
  onWorkflowUpdated: () => Promise<void>;
}) {
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<"text" | "pdf">("text");
  const [textContent, setTextContent] = useState("");
  const [textError, setTextError] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [pdfError, setPdfError] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [selectedSubId, setSelectedSubId] = useState<string | null>(null);
  const [reviewNotice, setReviewNotice] = useState<string | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [pollingSubId, setPollingSubId] = useState<string | null>(null);

  const submissions = useQuery({
    queryKey: ["task-submissions", taskId],
    queryFn: () => api.listTaskSubmissions(taskId),
  });

  const activeSub: SubmissionItem | null =
    submissions.data?.find((item) => item.id === selectedSubId) ??
    (submissions.data?.length ? submissions.data[submissions.data.length - 1] : null);

  const activeSubId = activeSub?.id ?? null;
  const activeEvent = latestSubmissionEvent(events, activeSubId);
  const isLatestAttempt = Boolean(
    activeSub && submissions.data?.length && activeSub.id === submissions.data[submissions.data.length - 1].id,
  );

  const qaQuery = useQuery({
    queryKey: ["submission-qa", activeSubId],
    queryFn: () => api.getSubmissionQA(activeSubId!),
    enabled: Boolean(activeSubId),
    retry: false,
  });

  const reviewQuery = useQuery({
    queryKey: ["submission-review", activeSubId],
    queryFn: () => api.getSubmissionReview(activeSubId!),
    enabled: Boolean(activeSubId),
    retry: false,
  });

  const evaluationQuery = useQuery({
    queryKey: ["task-evaluation", taskId],
    queryFn: () => api.getTaskEvaluation(taskId),
    enabled: Boolean(activeSubId),
    retry: false,
  });

  const pmMessages = useQuery({
    queryKey: ["session-messages", sessionId, "pm"],
    queryFn: () => api.listSessionMessages(sessionId, "pm"),
    enabled: Boolean(activeSubId),
  });

  async function refreshAllFeedback(subId: string) {
    await Promise.all([
      submissions.refetch(),
      onWorkflowUpdated(),
      queryClient.invalidateQueries({ queryKey: ["submission-qa", subId] }),
      queryClient.invalidateQueries({ queryKey: ["submission-review", subId] }),
      queryClient.invalidateQueries({ queryKey: ["task-evaluation", taskId] }),
      queryClient.invalidateQueries({ queryKey: ["session-messages", sessionId, "pm"] }),
    ]);
  }

  const processMutation = useMutation({
    mutationFn: (submissionId: string) => api.processSubmission(submissionId),
    onMutate: () => {
      setReviewError(null);
      setReviewNotice("Running QA audit, Senior Engineer review, and PM decision…");
    },
    onSuccess: async (res) => {
      setPollingSubId(null);
      setReviewNotice(
        res.pm_reply
          ? `Review completed (${formatLabel(res.task_status || res.submission_status)}).`
          : `Review completed: ${formatLabel(res.task_status || res.submission_status)}.`,
      );
      await refreshAllFeedback(res.submission_id);
    },
    onError: async (err, submissionId) => {
      if (err instanceof ApiError && err.status === 409) {
        setPollingSubId(submissionId);
        setReviewNotice("Review already running in background worker. Waiting for persisted results…");
        return;
      }
      setPollingSubId(null);
      setReviewNotice(null);
      setReviewError(
        err instanceof Error ? err.message : "Could not complete review processing. Retry below.",
      );
      await refreshAllFeedback(submissionId);
    },
  });

  // Poll when another process (409 WorkflowBusy) or background worker is processing the submission.
  useEffect(() => {
    const waitingOnEvent =
      activeSubId &&
      activeEvent &&
      (activeEvent.status === "pending" || activeEvent.status === "running") &&
      activeSub?.status === "submitted";

    const targetId = pollingSubId || (waitingOnEvent ? activeSubId : null);
    if (!targetId) return;

    const timer = window.setInterval(async () => {
      await onWorkflowUpdated();
      const updated = await submissions.refetch();
      const row = updated.data?.find((item) => item.id === targetId);
      if (row && row.status !== "submitted" && row.status !== "under_review") {
        setPollingSubId(null);
        setReviewNotice(`Review finished (${formatLabel(row.status)}).`);
        await refreshAllFeedback(targetId);
      }
    }, 2000);

    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pollingSubId, activeSubId, activeSub?.status, activeEvent?.status]);

  const textMutation = useMutation({
    mutationFn: (content: string) => api.submitTextSolution(taskId, content),
    onSuccess: async (created) => {
      setTextContent("");
      setTextError(null);
      setSelectedSubId(created.id);
      await submissions.refetch();
      await onWorkflowUpdated();
      processMutation.mutate(created.id);
    },
    onError: (err) => {
      setTextError(err instanceof Error ? err.message : "Text submission failed.");
    },
  });

  const pdfMutation = useMutation({
    mutationFn: (file: File) =>
      api.submitPdfSolution(taskId, file, (pct) => {
        setUploadProgress(pct);
      }),
    onMutate: () => {
      setUploadProgress(0);
      setPdfError(null);
    },
    onSuccess: async (created) => {
      setSelectedFile(null);
      setUploadProgress(null);
      setSelectedSubId(created.id);
      await submissions.refetch();
      await onWorkflowUpdated();
      processMutation.mutate(created.id);
    },
    onError: (err) => {
      setUploadProgress(null);
      setPdfError(err instanceof Error ? err.message : "PDF upload failed.");
    },
  });

  function handleTextSubmit(event: FormEvent) {
    event.preventDefault();
    const validation = validateTextSubmission(textContent);
    if (validation) {
      setTextError(validation);
      return;
    }
    setTextError(null);
    textMutation.mutate(textContent);
  }

  function handlePdfSubmit(event: FormEvent) {
    event.preventDefault();
    const validation = validatePdfFile(selectedFile);
    if (validation || !selectedFile) {
      setPdfError(validation ?? "Choose a PDF file to upload.");
      return;
    }
    setPdfError(null);
    pdfMutation.mutate(selectedFile);
  }

  const busySubmitting = textMutation.isPending || pdfMutation.isPending || processMutation.isPending;
  const latestSystemPm: ChatMessageItem | undefined = [...(pmMessages.data ?? [])]
    .reverse()
    .find((m) => m.sender === "assistant" && m.channel === "system");

  const qaPending = is404(qaQuery.error);
  const reviewPending = is404(reviewQuery.error);
  const canTriggerReview = Boolean(
    activeSub &&
      (activeSub.status === "submitted" || activeEvent?.status === "failed" || activeEvent?.status === "pending") &&
      !processMutation.isPending &&
      !pollingSubId,
  );

  const evalData = evaluationQuery.data;
  const categories = Object.entries(evalData?.categories ?? {}) as Array<[string, RubricCategoryScore]>;

  return (
    <div className="stack">
      <section className="panel stack-sm" aria-labelledby="submit-heading">
        <div className="section-row">
          <div>
            <h2 id="submit-heading" className="t-title">
              Submit solution
            </h2>
            <p className="muted t-body-sm">
              Submit directly as text or PDF. Each submission creates a new attempt for QA and Senior review.
            </p>
          </div>
          <div className="segmented" role="group" aria-label="Submission format">
            <button type="button" aria-pressed={mode === "text"} onClick={() => setMode("text")}>
              <FileText className="icon" aria-hidden="true" />
              Text
            </button>
            <button type="button" aria-pressed={mode === "pdf"} onClick={() => setMode("pdf")}>
              <Upload className="icon" aria-hidden="true" />
              PDF
            </button>
          </div>
        </div>

        {mode === "text" ? (
          <form className="stack-sm" onSubmit={handleTextSubmit} noValidate>
            <label className="field-label" htmlFor="solution-text-input">
              Code and explanation
            </label>
            <textarea
              id="solution-text-input"
              className="input textarea mono"
              rows={8}
              placeholder="Paste your implementation, test cases, and reasoning..."
              value={textContent}
              onChange={(e) => setTextContent(e.target.value)}
              disabled={busySubmitting}
            />
            <div className="section-row">
              <span className="mono muted t-body-sm">
                {textContent.trim().length.toLocaleString()} / {MAX_TEXT_SUBMISSION_LENGTH.toLocaleString()} chars
              </span>
              <Button
                type="submit"
                variant="primary"
                disabled={busySubmitting}
                icon={<Send className="icon" aria-hidden="true" />}
              >
                {textMutation.isPending ? "Submitting text…" : "Submit text solution"}
              </Button>
            </div>
            {textError && (
              <ErrorPanel title="Text submission problem">{textError}</ErrorPanel>
            )}
          </form>
        ) : (
          <form className="stack-sm" onSubmit={handlePdfSubmit} noValidate>
            <label className="field-label" htmlFor="solution-pdf-input">
              PDF document (max 10 MB, 100 pages)
            </label>
            <input
              id="solution-pdf-input"
              type="file"
              accept=".pdf,application/pdf"
              className="input file-input"
              onChange={(e) => {
                const file = e.target.files?.[0] ?? null;
                setSelectedFile(file);
                setPdfError(file ? validatePdfFile(file) : null);
              }}
              disabled={busySubmitting}
            />
            {selectedFile && (
              <p className="muted t-body-sm mono">
                Selected: {selectedFile.name} ({formatBytes(selectedFile.size)})
              </p>
            )}
            {uploadProgress !== null && (
              <div className="upload-progress" role="status" aria-live="polite">
                <div className="score-meter">
                  <span style={{ inlineSize: `${uploadProgress}%` }} />
                </div>
                <span className="mono t-body-sm">Uploading PDF: {uploadProgress}%</span>
              </div>
            )}
            <div className="action-row">
              <Button
                type="submit"
                variant="primary"
                disabled={busySubmitting || !selectedFile}
                icon={<Upload className="icon" aria-hidden="true" />}
              >
                {pdfMutation.isPending ? "Uploading PDF…" : "Upload PDF solution"}
              </Button>
            </div>
            {pdfError && <ErrorPanel title="PDF submission problem">{pdfError}</ErrorPanel>}
          </form>
        )}

        {reviewNotice && (
          <p className="t-body-sm muted" role="status" aria-live="polite">
            {reviewNotice}
          </p>
        )}
        {reviewError && (
          <ErrorPanel
            title="Review processing interrupted"
            action={
              activeSubId ? (
                <Button onClick={() => processMutation.mutate(activeSubId)} disabled={processMutation.isPending}>
                  Retry review
                </Button>
              ) : undefined
            }
          >
            {reviewError}
          </ErrorPanel>
        )}
      </section>

      <section className="panel stack-sm" aria-labelledby="feedback-heading">
        <div className="section-row">
          <div>
            <h2 id="feedback-heading" className="t-title">
              Submission history & review feedback
            </h2>
            <p className="muted t-body-sm">
              Task status: <span className="mono">{formatLabel(taskStatus)}</span>
            </p>
          </div>
          <Button
            onClick={() => activeSubId && void refreshAllFeedback(activeSubId)}
            disabled={!activeSubId}
            icon={<RefreshCw className="icon" aria-hidden="true" />}
          >
            Refresh feedback
          </Button>
        </div>

        {submissions.isPending && <p className="muted t-body-sm">Loading submissions…</p>}
        {submissions.isError && (
          <ErrorPanel title="Could not load submissions" action={<Button onClick={() => submissions.refetch()}>Try again</Button>}>
            {submissions.error instanceof Error ? submissions.error.message : "Failed to load task submissions."}
          </ErrorPanel>
        )}

        {submissions.isSuccess && submissions.data.length === 0 && (
          <EmptyPanel title="No submissions yet">
            Submit a text or PDF solution above to start QA and Senior Engineer review.
          </EmptyPanel>
        )}

        {submissions.isSuccess && submissions.data.length > 0 && activeSub && (
          <>
            <div className="attempt-strip" role="group" aria-label="Submission attempts">
              {submissions.data.map((sub) => (
                <button
                  key={sub.id}
                  type="button"
                  className={`attempt-btn mono ${sub.id === activeSub.id ? "attempt-btn-active" : ""}`}
                  aria-pressed={sub.id === activeSub.id}
                  onClick={() => setSelectedSubId(sub.id)}
                >
                  Attempt #{sub.attempt_number} · {sub.submission_type} · {formatLabel(sub.status)}
                </button>
              ))}
            </div>

            <TitleBlock
              cells={[
                { label: "Attempt", value: `#${activeSub.attempt_number}`, mono: true },
                { label: "Format", value: activeSub.submission_type, mono: true },
                { label: "Submission status", value: formatLabel(activeSub.status) },
                { label: "Extraction", value: formatLabel(activeSub.extraction_status) },
                ...(activeSub.extraction_metadata.page_count
                  ? [{ label: "Pages", value: String(activeSub.extraction_metadata.page_count), mono: true }]
                  : []),
                ...(activeSub.extraction_metadata.total_characters !== undefined
                  ? [
                      {
                        label: "Extracted characters",
                        value: String(activeSub.extraction_metadata.total_characters),
                        mono: true,
                      },
                    ]
                  : []),
              ]}
            />

            {activeSub.extraction_metadata.has_unverified_visuals && (
              <p className="muted t-body-sm">
                Note: PyMuPDF detected embedded images/diagrams that cannot be visually verified without text.
              </p>
            )}

            {canTriggerReview && (
              <div className="action-row">
                <Button
                  variant="primary"
                  onClick={() => processMutation.mutate(activeSub.id)}
                  disabled={processMutation.isPending}
                >
                  Run review pipeline now
                </Button>
              </div>
            )}

            <div className="feedback-block stack-sm">
              <div className="section-row">
                <h3 className="context-title">QA Engineer assessment</h3>
                {qaQuery.data && (
                  <Verdict kind={qaStatusToVerdict(qaQuery.data.verdict || qaQuery.data.status)} />
                )}
                {qaPending && <Verdict kind="pending" label="Pending QA audit" />}
              </div>
              {qaQuery.data && (
                <>
                  {qaQuery.data.explanation && <p>{qaQuery.data.explanation}</p>}
                  {qaQuery.data.evaluation_methods.length > 0 && (
                    <p className="t-body-sm muted mono">
                      Methods: {qaQuery.data.evaluation_methods.map(formatLabel).join(", ")}
                    </p>
                  )}
                  {qaQuery.data.findings.length > 0 && (
                    <CheckList label="Acceptance criteria findings">
                      {qaQuery.data.findings.map((finding, idx) => (
                        <CheckRow
                          key={`${finding.criterion}-${idx}`}
                          kind={qaStatusToVerdict(finding.status)}
                          label={finding.criterion}
                          detail={finding.detail}
                        >
                          <EvidenceRef
                            type={formatEvidenceKind(finding.evidence_type)}
                            reference={`${formatLabel(finding.evaluation_method)} · ${formatLabel(finding.evidence_type)}`}
                          />
                        </CheckRow>
                      ))}
                    </CheckList>
                  )}
                </>
              )}
              {qaQuery.isError && !qaPending && (
                <ErrorPanel title="Could not load QA report">
                  {qaQuery.error instanceof Error ? qaQuery.error.message : "Failed to load QA report."}
                </ErrorPanel>
              )}
            </div>

            <div className="feedback-block stack-sm">
              <div className="section-row">
                <h3 className="context-title">Senior Engineer review</h3>
                {reviewQuery.data && <Verdict kind={qaStatusToVerdict(reviewQuery.data.verdict)} />}
                {reviewPending && <Verdict kind="pending" label="Pending Senior review" />}
              </div>
              {reviewQuery.data && (
                <>
                  {reviewQuery.data.findings.reply && <p>{reviewQuery.data.findings.reply}</p>}
                  {reviewQuery.data.findings.findings && reviewQuery.data.findings.findings.length > 0 && (
                    <ul className="plain-list">
                      {reviewQuery.data.findings.findings.map((line, idx) => (
                        <li key={idx}>{line}</li>
                      ))}
                    </ul>
                  )}
                  {(reviewQuery.data.findings.evidence_references ?? reviewQuery.data.findings.evidence ?? [])
                    .length > 0 && (
                    <div className="chat-evidence">
                      {(reviewQuery.data.findings.evidence_references ?? reviewQuery.data.findings.evidence ?? []).map(
                        (ev, idx) => (
                          <EvidenceRef
                            key={`${ev.kind}-${ev.reference}-${idx}`}
                            type={formatEvidenceKind(ev.kind)}
                            reference={ev.reference}
                          />
                        ),
                      )}
                    </div>
                  )}
                </>
              )}
              {reviewQuery.isError && !reviewPending && (
                <ErrorPanel title="Could not load Senior review">
                  {reviewQuery.error instanceof Error ? reviewQuery.error.message : "Failed to load Senior review."}
                </ErrorPanel>
              )}
            </div>

            {latestSystemPm && (
              <div className="feedback-block stack-sm">
                <h3 className="context-title">Project Manager update</h3>
                <p>{latestSystemPm.content}</p>
              </div>
            )}

            {isLatestAttempt && evalData && evalData.status !== "insufficient_evidence" && (
              <div className="feedback-block stack-sm">
                <div className="section-row">
                  <h3 className="context-title">Rubric evaluation</h3>
                  {typeof evalData.aggregate === "number" && (
                    <span className="mono">
                      {evalData.aggregate.toFixed(1)}% ·{" "}
                      {evalData.critical_gate_passed ? "Gate passed" : "Revision required"}
                    </span>
                  )}
                </div>
                {categories.length > 0 && (
                  <ul className="score-list">
                    {categories.map(([key, cat]) => {
                      const score = typeof cat.score === "number" ? Math.round(cat.score) : null;
                      return (
                        <li key={key} className="score-row">
                          <div className="score-text">
                            <span className="score-label">{formatLabel(key)}</span>
                            <span className="muted t-body-sm">{formatLabel(cat.status)}</span>
                          </div>
                          <span className="score-weight mono">{Math.round((cat.weight ?? 0) * 100)}%</span>
                          <div className="score-meter" aria-hidden="true">
                            <span style={{ inlineSize: `${score ?? 0}%` }} />
                          </div>
                          <span className="score-value mono">{score === null ? "N/A" : `${score} / 100`}</span>
                        </li>
                      );
                    })}
                  </ul>
                )}
                {evalData.recommendations && evalData.recommendations.length > 0 && (
                  <ul className="plain-list t-body-sm">
                    {evalData.recommendations.map((rec, idx) => (
                      <li key={idx}>{rec}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
