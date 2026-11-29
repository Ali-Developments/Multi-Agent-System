import React, { lazy, Suspense } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { WorkspaceProvider, useWorkspace } from './context/WorkspaceContext';
import { WorkspaceShell } from './components/shell/WorkspaceShell';
import { OnboardingPage } from './components/onboarding/OnboardingPage';
import { ProjectCatalogPage } from './components/projects/ProjectCatalogPage';
import './index.css';

const Tasks = lazy(() => import('./components/tasks/TaskWorkspace'));
const Chat = lazy(() => import('./components/chat/ChatPage'));
const Performance = lazy(() => import('./components/performance/PerformancePage'));
const Voice = lazy(() => import('./components/voice/VoicePage'));
const Profile = lazy(() => import('./components/onboarding/ProfilePage'));
const client = new QueryClient({ defaultOptions: { queries: { staleTime: 10000, retry: 1 } } });
function App() {
  const { user, isAuthLoading, activeSessionId, activeRole, catalogError } = useWorkspace();
  if (isAuthLoading) return <div className="loading-page" role="status">Opening your workspace…</div>;
  if (!user) return <OnboardingPage />;
  return <WorkspaceShell>{catalogError && <p role="alert" className="notice error">{catalogError}</p>}
    <Suspense fallback={<div className="loading-page" role="status">Loading workspace…</div>}>
      <Routes>
        <Route path="/" element={activeSessionId ? <Tasks key={activeSessionId} /> : <Navigate to="/projects" replace />} />
        <Route path="/projects" element={<ProjectCatalogPage />} />
        <Route path="/chat" element={<Chat key={`${activeSessionId}:${activeRole}`} />} />
        <Route path="/voice" element={<Voice key={activeSessionId} />} />
        <Route path="/performance" element={<Performance />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  </WorkspaceShell>;
}
createRoot(document.getElementById('root')!).render(<React.StrictMode><QueryClientProvider client={client}><BrowserRouter><WorkspaceProvider><App /></WorkspaceProvider></BrowserRouter></QueryClientProvider></React.StrictMode>);
