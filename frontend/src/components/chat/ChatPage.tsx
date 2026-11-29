import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Send, Square, MessageSquare } from 'lucide-react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { api } from '../../lib/api';
import { AGENT_DIRECTORY, AGENT_ROLES } from '../../design-system/tokens';
import { AgentAvatar } from '../shared/AgentAvatar';
import { Heading, EmptySession, ErrorNotice, Badge, human } from '../shared/UI';
import { Markdown } from './Markdown';
import type { AgentRole } from '../../types/api';

export default function ChatPage() {
  const { activeSession, activeSessionId, activeRole, setActiveRole, token } = useWorkspace();
  const [draft, setDraft] = useState('');
  const [reply, setReply] = useState('');
  const [sent, setSent] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>();
  const [status, setStatus] = useState('');
  const controller = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const history = useQuery({ queryKey: ['messages', activeSessionId, activeRole, token], enabled: !!activeSessionId, queryFn: () => api.listSessionMessages(activeSessionId, activeRole) });
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => { if (follow.current) bottom.current?.scrollIntoView({ block: 'nearest' }); }, [reply, history.data, sent]);
  if (!activeSessionId) return <EmptySession/>;
  const agent = AGENT_DIRECTORY[activeRole];
  function changeRole(role: AgentRole) { if (pending) return; setActiveRole(role); setReply(''); setSent(''); setError(null); setStatus(''); }
  async function send(event: React.FormEvent) {
    event.preventDefault(); if (!draft.trim() || pending) return;
    const text = draft.trim(); const id = crypto.randomUUID();
    const conversation = history.data?.at(-1)?.conversation_id || crypto.randomUUID();
    setDraft(''); setSent(text); setReply(''); setError(null); setStatus('Your coworker is reviewing the context…'); setPending(true); follow.current = true;
    const abort = new AbortController(); controller.current = abort;
    let completed = false;
    try {
      await api.streamAgentMessage(activeRole, { request_id: id, session_id: activeSessionId, conversation_id: conversation, task_id: activeSession?.tasks[0]?.id, message: text }, {
        onDelta: delta => { setStatus('Receiving response…'); setReply(prev => prev + delta); },
        onFinal: result => { setReply(result.reply); completed = true; setStatus('Response saved.'); },
        onError: code => { throw new Error(`Your coworker could not finish: ${code}. You can retry your message.`); },
      }, abort.signal);
    } catch (e) { if (abort.signal.aborted) setStatus('Stopped receiving. The server may have saved a partial turn; check history before retrying.'); else setError(e); setDraft(text); }
    finally { const refreshed = await history.refetch(); if (completed && refreshed.data?.some(m => m.request_id === id && m.sender === 'assistant')) { setReply(''); setSent(''); } setPending(false); controller.current = null; }
  }
  return <div className="page-stack chat-page"><Heading eyebrow="COWORKER CHANNELS" title="A conversation with your team.">Ask for clarity, discuss tradeoffs, or work through a blocker together.</Heading>
    <div className="role-tabs" aria-label="Select coworker">{AGENT_ROLES.map(role => <button disabled={pending} key={role} aria-pressed={activeRole === role} onClick={() => changeRole(role)}><AgentAvatar role={role}/><span><strong>{AGENT_DIRECTORY[role].name}</strong><small>{AGENT_DIRECTORY[role].jobTitle}</small></span></button>)}</div>
    <section className="chat-panel"><div className="chat-header"><AgentAvatar role={activeRole}/><div><h2>{agent.jobTitle}</h2><p className="muted text-sm">{activeSession?.tasks[0]?.title || 'Project conversation'}</p></div><Badge>{pending ? 'Responding' : 'Text channel'}</Badge></div>
      <div className="chat-messages" onScroll={e => { const el = e.currentTarget; follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 100; }}>
        <ErrorNotice error={history.error}/>{history.isLoading && <p role="status">Loading conversation…</p>}
        {!history.isLoading && !history.data?.length && !sent && <div className="empty-state"><MessageSquare size={30}/><h3>Start with what you’re working on.</h3><p>{agent.tagline}</p><button className="button" onClick={() => setDraft('Help me understand the acceptance criteria for my assigned task.')}>Discuss the acceptance criteria</button></div>}
        {history.data?.map(m => <article className={`chat-message ${m.sender}`} key={m.id}><div className="message-meta"><strong>{m.sender === 'user' ? 'You' : agent.name}</strong><time dateTime={m.created_at}>{new Date(m.created_at).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}</time><span>{human(m.delivery_status)}</span></div><Markdown text={m.content}/></article>)}
        {sent && <article className="chat-message user"><div className="message-meta"><strong>You</strong><span>Current turn</span></div><Markdown text={sent}/></article>}
        {reply && <article className="chat-message assistant"><div className="message-meta"><strong>{agent.name}</strong><span>{pending ? 'Streaming' : 'Current response'}</span></div><Markdown text={reply}/></article>}
        <div ref={bottom}/>
      </div>
      <form className="chat-composer" onSubmit={send}><ErrorNotice error={error}/><p role="status" className="muted text-sm">{status}</p><label htmlFor="chat-message" className="sr-only">Message {agent.jobTitle}</label><textarea id="chat-message" rows={3} maxLength={16000} value={draft} onChange={e => setDraft(e.target.value)} placeholder={`Message your ${agent.jobTitle.toLowerCase()}…`} onKeyDown={e => { if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }}/><div className="composer-footer"><span className="muted text-xs">Ctrl / ⌘ + Enter to send · AI responses can be mistaken.</span>{pending ? <button type="button" className="button" onClick={() => controller.current?.abort()}><Square size={14}/> Stop</button> : <button className="button primary" disabled={!draft.trim()}><Send size={15}/> Send message</button>}</div></form>
    </section>
  </div>;
}
