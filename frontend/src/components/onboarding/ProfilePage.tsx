import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useWorkspace } from '../../context/WorkspaceContext';
import { api } from '../../lib/api';
import { Heading, ErrorNotice } from '../shared/UI';
export default function ProfilePage() {
  const { user, token } = useWorkspace();
  const client = useQueryClient();
  const [name, setName] = useState(user?.name || '');
  const [level, setLevel] = useState(user?.preferences.experience_level || 'junior');
  const [focus, setFocus] = useState(user?.preferences.focus_area || 'backend_python');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const [notice, setNotice] = useState('');
  return <div className="page-stack"><Heading eyebrow="YOUR WORKSPACE" title="Developer profile">Your learning preferences and access to this workspace.</Heading><form className="panel form-stack max-w-2xl" onSubmit={async e => {e.preventDefault(); setBusy(true); setError(null); try {const profile = await api.updateMe({name, preferences:{...user?.preferences, experience_level:level, focus_area:focus}}); client.setQueryData(['me',token], profile); setNotice('Profile saved.');}catch(err){setError(err);}finally{setBusy(false);}}}>
    <label>Display name<input className="profile-input" value={name} onChange={e=>setName(e.target.value)} required maxLength={100} autoComplete="name"/></label>
    <label>Experience level<select value={level} onChange={e=>setLevel(e.target.value)}><option value="junior">Junior Engineer</option><option value="mid">Mid-Level Engineer</option></select></label>
    <label>Learning focus<select value={focus} onChange={e=>setFocus(e.target.value)}><option value="backend_python">Python Backend & Storage</option><option value="fullstack_fastapi">FastAPI & Web Systems</option></select></label>
    <ErrorNotice error={error}/><p role="status">{notice}</p><button disabled={busy} className="button primary">{busy ? 'Saving…' : 'Save profile'}</button>
  </form><section className="panel max-w-2xl"><h2>Workspace access token</h2><p className="muted my-4">This browser remembers your access token. Save a private copy to resume your workspace in another browser. Anyone with this token can access your account.</p><button className="button" onClick={async()=>{try{await navigator.clipboard.writeText(token);setNotice('Access token copied. Store it privately.');}catch(e){setError(e);}}}>Copy my access token</button></section></div>;
}
