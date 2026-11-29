import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { FileText, Upload, ArrowUpRight, CheckCircle2, Circle } from 'lucide-react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { api } from '../../lib/api';
import { Badge, Heading, ErrorNotice, human, optional } from '../shared/UI';
import { Assessment } from '../performance/Assessment';
import type { SubmissionItem, TaskItem } from '../../types/api';

export default function TaskWorkspace() {
  const { activeSession, activeSessionId, isSessionLoading, refreshWorkspace } = useWorkspace();
  const [selected, setSelected] = useState('');
  const [onboarding, setOnboarding] = useState(false);
  const [error, setError] = useState<unknown>();
  const task = activeSession?.tasks.find(t => t.id === selected) || activeSession?.tasks[0];
  if (isSessionLoading) return <div className="loading-page" role="status">Loading assignment…</div>;
  return <div className="page-stack">
    <Heading eyebrow="YOUR ENGINEERING DESK" title={activeSession?.project?.name || 'Task workspace'}><span>{activeSession?.scenario?.context.business_context || 'A focused space to investigate, build, and review.'}</span></Heading>
    <ErrorNotice error={error} />
    {!task ? <section className="panel empty-state"><h2>Your team is preparing the assignment.</h2><p>If onboarding was interrupted, resume it here.</p><button className="button primary" disabled={onboarding} onClick={async () => { setOnboarding(true); setError(null); try { await api.onboardSession(activeSessionId); await refreshWorkspace(); } catch (e) { setError(e); } finally { setOnboarding(false); } }}>{onboarding ? 'Meeting the Client and PM…' : 'Resume onboarding'}</button></section> : <>
      <div className="task-tabs" aria-label="Assigned tasks">{activeSession?.tasks.map(t => <button key={t.id} aria-pressed={task.id === t.id} className="button" onClick={() => setSelected(t.id)}>{t.title}<Badge>{human(t.status)}</Badge></button>)}</div>
      <TaskDetail key={task.id} task={task} />
    </>}
  </div>;
}

function TaskDetail({ task }: { task: TaskItem }) {
  const { activeSession, activeSessionId, token, refreshWorkspace, setActiveRole } = useWorkspace();
  const client = useQueryClient();
  const [attemptId, setAttemptId] = useState('');
  const [mode, setMode] = useState<'text' | 'pdf'>('text');
  const draftKey = `nile-draft:${activeSession?.user_id}:${task.id}`;
  const [text, setText] = useState(() => sessionStorage.getItem(draftKey) || '');
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<unknown>();
  const [notice, setNotice] = useState('');
  useEffect(() => { sessionStorage.setItem(draftKey, text); }, [draftKey, text]);
  useEffect(() => { const warn = (event: BeforeUnloadEvent) => { if (busy || text.trim() || file) event.preventDefault(); }; window.addEventListener('beforeunload', warn); return () => window.removeEventListener('beforeunload', warn); }, [busy, text, file]);
  const submissions = useQuery({ queryKey: ['submissions', task.id, token], queryFn: () => api.listTaskSubmissions(task.id), refetchInterval: 3000 });
  const events = useQuery({ queryKey: ['events', activeSessionId, token], queryFn: () => api.listSessionEvents(activeSessionId), refetchInterval: 3000 });
  const attempts = [...(submissions.data || [])].sort((a, b) => b.attempt_number - a.attempt_number);
  const selected = attempts.find(s => s.id === attemptId) || attempts[0];
  const review = useQuery({ queryKey: ['review', selected?.id, token], enabled: !!selected, queryFn: async () => {
    const [qa, senior, assessment] = await Promise.all([optional(api.getSubmissionQA(selected!.id)), optional(api.getSubmissionReview(selected!.id)), optional(api.getTaskEvaluation(task.id))]);
    return { qa, senior, assessment: assessment?.evaluated_attempt_number === selected?.attempt_number ? assessment : null };
  }, refetchInterval: 3000 });
  const requirement = [...(activeSession?.requirements || [])].sort((a, b) => b.version - a.version)[0];
  const selectedEvent = selected ? events.data?.find(e => e.kind === 'submission' && e.payload.submission_id === selected.id) : undefined;
  const stages = [
    ['Received', !!selected], ['QA assessment', !!review.data?.qa], ['Senior review', !!review.data?.senior],
    ['PM decision', selectedEvent?.status === 'done'], ['Evaluation', !!review.data?.assessment],
  ] as const;
  async function process(sub: SubmissionItem) {
    setNotice('Submission saved. Your team is reviewing the evidence.');
    await api.processSubmission(sub.id);
    await Promise.all([client.invalidateQueries({ queryKey: ['review'] }), client.invalidateQueries({ queryKey: ['submissions'] }), client.invalidateQueries({ queryKey: ['events'] }), refreshWorkspace()]);
    setNotice('Review saved. Read the feedback below before your next step.');
  }
  async function submit(event: React.FormEvent) {
    event.preventDefault(); setError(null); setBusy(true); setProgress(null);
    try {
      if (mode === 'pdf' && (!file || !file.name.toLowerCase().endsWith('.pdf') || file.size > 10 * 1024 * 1024)) throw new Error('Choose a PDF up to 10 MB.');
      const sub = mode === 'text' ? await api.submitTextSolution(task.id, text) : await api.submitPdfSolution(task.id, file!, setProgress);
      setAttemptId(sub.id); setText(''); setFile(null);
      await client.invalidateQueries({ queryKey: ['submissions'] });
      await process(sub);
    } catch (e) { setError(e); setNotice('Your saved submission remains available if review was interrupted.'); } finally { setBusy(false); }
  }
  return <>
    <div className="assignment-heading"><div><div className="eyebrow">ASSIGNED TASK · {task.priority} PRIORITY</div><h2>{task.title}</h2></div><Badge>{human(task.status)}</Badge></div>
    <div className="work-grid">
      <section className="panel brief"><div className="section-title"><h3>The brief</h3><Badge>Requirements v{requirement?.version || 1}</Badge></div>
        <h4>Business requirements</h4><ul className="check-list">{(requirement?.content.requirements || []).map((r, i) => <li key={i}><Circle size={14} /><span>{r}</span></li>)}</ul>
        <h4>Acceptance criteria</h4><ol className="criteria-list">{(requirement?.content.acceptance_criteria || []).map((c, i) => <li key={i}><span className="criterion-number">{String(i + 1).padStart(2, '0')}</span><span>{c}</span></li>)}</ol>
        <div className="brief-footer"><Link to="/chat" onClick={() => setActiveRole('senior')} className="button">Discuss with Senior <ArrowUpRight size={15}/></Link><a className="text-link" href={activeSession?.project?.source_url} target="_blank" rel="noreferrer">View source ↗</a></div>
      </section>
      <section className="panel"><div className="section-title"><h3>Your solution</h3><span className="muted text-sm">Text or PDF</span></div>
        <p className="muted text-sm mb-5">Share your implementation, reasoning, and testing evidence. Written claims do not certify that code runs.</p>
        <div className="segmented"><button className="button" aria-pressed={mode === 'text'} onClick={() => setMode('text')}><FileText size={16}/> Write solution</button><button className="button" aria-pressed={mode === 'pdf'} onClick={() => setMode('pdf')}><Upload size={16}/> Upload PDF</button></div>
        <form onSubmit={submit} className="form-stack">
          {mode === 'text' ? <label>Solution text<textarea aria-label="Solution text" value={text} onChange={e => setText(e.target.value)} required minLength={20} maxLength={200000} rows={12} placeholder="Explain the changes, include relevant code, and describe what you tested…" /></label> : <label className="upload-zone"><Upload size={28}/><strong>Choose your solution document</strong><span>PDF · up to 10 MB · 100 pages</span><input aria-label="Solution PDF" type="file" accept="application/pdf,.pdf" required onChange={e => setFile(e.target.files?.[0] || null)} /><small>Scanned pages and diagrams may need additional text evidence.</small></label>}
          {progress !== null && <div role="status">Upload: {progress}%<progress value={progress} max={100}/></div>}
          <ErrorNotice error={error}/><p role="status" className="muted text-sm">{busy ? 'Processing your submission. Reviews may take a minute…' : notice}</p>
          <button className="button primary w-full" disabled={busy || ['completed', 'approved'].includes(task.status)} type="submit">{busy ? 'Review in progress…' : attempts.length ? 'Submit revised solution' : 'Submit for review'}<ArrowUpRight size={16}/></button>
        </form>
      </section>
    </div>
    <section className="panel"><div className="section-title"><h3>Review progress</h3>{selected && <Badge>Attempt {selected.attempt_number}</Badge>}</div>
      <div className="review-pipeline">{stages.map(([name, complete]) => <div key={name} className={complete ? 'stage complete' : 'stage'}>{complete ? <CheckCircle2 size={20}/> : <Circle size={20}/>}<span>{name}</span><small>{complete ? 'Recorded' : 'Awaiting evidence'}</small></div>)}</div>
      <p className="muted text-sm">{selectedEvent ? `Workflow: ${human(selectedEvent.status)}${selectedEvent.error ? ` · ${selectedEvent.error}` : ''}` : 'Your review starts when you submit a solution.'}</p>
      {selected && !['done','running'].includes(selectedEvent?.status || '') && <button className="button mt-3" disabled={busy} onClick={async () => { setBusy(true); setError(null); try { await process(selected); } catch(e) { setError(e); } finally {setBusy(false);} }}>Resume review</button>}
    </section>
    <ErrorNotice error={submissions.error || events.error || review.error}/>
    {attempts.length > 0 && <section className="panel"><div className="section-title"><h3>Submission history</h3><label>Review attempt <select value={selected?.id} onChange={e => setAttemptId(e.target.value)}>{attempts.map(s => <option key={s.id} value={s.id}>#{s.attempt_number} · {s.submission_type} · {human(s.status)}</option>)}</select></label></div>
      {selected && <><p className="muted text-sm">{new Date(selected.submitted_at).toLocaleString()} · Requirements v{selected.requirements_version} · {human(selected.extraction_status)}</p><details className="mt-4"><summary>Read submitted evidence{selected.extraction_metadata.page_count ? ` · ${selected.extraction_metadata.page_count} pages` : ''}</summary><pre className="submitted-text">{selected.extracted_content || selected.text_content || 'No extractable text.'}</pre>{selected.extraction_metadata.pages?.map(p => <p className="muted text-sm" key={p.page_number}>Page {p.page_number}: {p.char_count} characters · {human(p.status)}</p>)}</details></>}
    </section>}
    <div className="work-grid">
      <section className="panel"><div className="section-title"><h3>QA feedback</h3><Badge>{human(review.data?.qa?.verdict)}</Badge></div>{review.data?.qa ? <><p className="notice">Assessment methods: {review.data.qa.evaluation_methods.map(human).join(', ')}. Only executed test evidence verifies runtime behavior.</p>{review.data.qa.findings.map((f, i) => <article className="finding" key={i}><div className="section-title"><h4>{f.criterion}</h4><Badge>{human(f.status)}</Badge></div><p>{f.detail}</p><small className="muted">{human(f.evaluation_method)} · {human(f.evidence_type)}</small></article>)}<p>{review.data.qa.explanation}</p></> : <p className="muted">The QA engineer’s evidence and criterion-by-criterion findings will appear here.</p>}</section>
      <section className="panel"><div className="section-title"><h3>Senior Engineer feedback</h3><Badge>{human(review.data?.senior?.verdict)}</Badge></div>{review.data?.senior ? <><p className="whitespace-pre-wrap leading-relaxed">{review.data.senior.findings.reply}</p><ul className="feedback-list">{review.data.senior.findings.findings?.map((f,i) => <li key={i}>{f}</li>)}</ul>{(review.data.senior.findings.evidence_references || review.data.senior.findings.evidence || []).map((e,i) => <code className="evidence-ref" key={i}>{e.kind}: {e.reference}</code>)}</> : <p className="muted">Technical review, maintainability advice, and revision requests will appear here.</p>}</section>
    </div>
    {review.data?.assessment && <section className="panel"><h3 className="mb-5">Developer assessment · attempt {selected?.attempt_number}</h3><Assessment value={review.data.assessment}/></section>}
  </>;
}
