import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useNavigate, useLocation } from "react-router-dom";
import { useWorkspace } from "../../context/WorkspaceContext";
import {
  AGENT_DIRECTORY,
  AGENT_ROLES,
  getTaskStatusMeta,
} from "../../design-system/tokens";
import { AgentAvatar } from "../shared/AgentAvatar";
import {
  Terminal,
  FolderGit2,
  Kanban,
  MessageSquare,
  Mic,
  BarChart3,
  LogOut,
  PlusCircle,
  RefreshCw,
  Menu,
  X,
  Building2,
  GitCommit,
  CheckCircle2,
  ChevronRight,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Task Workspace", icon: Kanban, shortcut: "⌘1" },
  { to: "/projects", label: "Project Catalog", icon: FolderGit2, shortcut: "⌘2" },
  { to: "/chat", label: "Coworker Channels", icon: MessageSquare, shortcut: "⌘3" },
  { to: "/voice", label: "Voice Meeting Room", icon: Mic, shortcut: "⌘4" },
  { to: "/performance", label: "Developer Performance", icon: BarChart3, shortcut: "⌘5" },
];

export function WorkspaceShell({ children }: { children: ReactNode }) {
  const {
    user,
    logout,
    sessions,
    activeSessionId,
    setActiveSessionId,
    activeSession,
    activeRole,
    setActiveRole,
    refreshWorkspace,
  } = useWorkspace();

  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);

  useEffect(() => { const close = (e: KeyboardEvent) => { if (e.key === "Escape") setMobileMenuOpen(false); }; window.addEventListener("keydown", close); return () => window.removeEventListener("keydown", close); }, []);

  const primaryTask = activeSession?.tasks?.[0] || null;
  const taskStatusMeta = getTaskStatusMeta(primaryTask?.status);

  const handleRefresh = async () => {
    setIsRefreshing(true);
    try {
      await refreshWorkspace();
    } finally {
      setIsRefreshing(false);
    }
  };

  const openAgentChannel = (role: (typeof AGENT_ROLES)[number]) => {
    setActiveRole(role);
    setMobileMenuOpen(false);
    if (location.pathname !== "/chat" && location.pathname !== "/voice") {
      navigate("/chat");
    }
  };

  return (
    <div className="min-h-screen bg-[#0A0D12] text-[#F8FAFC] flex flex-col">
      <a
        href="#main-workspace-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-emerald-500 focus:px-4 focus:py-2 focus:font-mono focus:text-xs focus:font-bold focus:text-[#052E16]"
      >
        Skip to main workspace content
      </a>

      {/* Top System Command Bar */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[#1E293B] bg-[#0F141C]/95 px-4 backdrop-blur-md">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            aria-label={mobileMenuOpen ? "Close navigation sidebar" : "Open navigation sidebar"}
            aria-expanded={mobileMenuOpen}
            className="lg:hidden rounded-lg border border-[#1E293B] bg-[#151C28] p-2 text-slate-300 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
          >
            {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>

          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
              <Terminal className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="hidden sm:block">
              <div className="flex items-center gap-2">
                <span className="max-w-[200px] truncate font-mono text-xs font-bold tracking-tight text-slate-100" translate="no">
                  {user?.company?.name || "Nile Software Systems"}
                </span>
                <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[10px] text-emerald-400">
                  WORKSPACE
                </span>
              </div>
            </div>
          </div>

          <ChevronRight className="hidden md:block h-3.5 w-3.5 text-slate-600" aria-hidden="true" />

          {/* Active Session Switcher */}
          <div className="flex items-center gap-2 min-w-0">
            <label htmlFor="active-session-select" className="sr-only">
              Select active simulation session
            </label>
            <select
              id="active-session-select"
              value={activeSessionId}
              onChange={(e) => setActiveSessionId(e.target.value)}
              className="max-w-[110px] sm:max-w-[180px] xl:max-w-xs truncate rounded-lg border border-[#1E293B] bg-[#0A0D12] px-2.5 py-1.5 font-mono text-xs text-slate-200 focus:border-emerald-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
            >
              {sessions.length === 0 ? (
                <option value="" className="bg-[#0A0D12] text-slate-400">
                  No active session — Select a scenario
                </option>
              ) : (
                sessions.map((s) => (
                  <option
                    key={s.id}
                    value={s.id}
                    className="bg-[#0A0D12] text-slate-100"
                  >
                    {s.repository} · {s.scenario_title}
                  </option>
                ))
              )}
            </select>

            <button
              type="button"
              onClick={() => navigate("/projects")}
              aria-label="Start new scenario session"
              className="hidden lg:inline-flex items-center gap-1.5 rounded-lg border border-[#1E293B] bg-[#151C28] px-2.5 py-1.5 font-mono text-xs text-slate-200 hover:border-slate-600 hover:bg-[#1C2536] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 cursor-pointer"
            >
              <PlusCircle className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              <span className="whitespace-nowrap">New Session</span>
            </button>
          </div>
        </div>

        {/* Right Status & Developer Profile */}
        <div className="flex items-center gap-2.5">
          {activeSession?.project ? (
            <div className="hidden 2xl:flex items-center gap-2 rounded-lg border border-[#1E293B] bg-[#0A0D12] px-2.5 py-1 font-mono text-[11px] text-slate-400">
              <GitCommit className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              <span translate="no">{activeSession.project.repository}</span>
              <span className="text-slate-600">@</span>
              <code className="text-slate-300" translate="no">
                {activeSession.project.base_commit_sha?.slice(0, 8)}
              </code>
            </div>
          ) : null}

          {primaryTask ? (
            <span
              className={`hidden xl:inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[11px] font-medium ${taskStatusMeta.borderClass} ${taskStatusMeta.bgClass} ${taskStatusMeta.colorClass}`}
            >
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              {taskStatusMeta.label}
            </span>
          ) : null}

          <button
            type="button"
            onClick={handleRefresh}
            aria-label="Refresh workspace state"
            className="rounded-lg border border-[#1E293B] bg-[#151C28] p-2 text-slate-300 hover:bg-[#1C2536] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 cursor-pointer"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${isRefreshing ? "animate-spin text-emerald-400" : ""}`}
              aria-hidden="true"
            />
          </button>

          <div className="flex items-center gap-2 rounded-lg border border-[#1E293B] bg-[#151C28] px-2.5 py-1">
            <div className="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true" />
            <button aria-label="Open developer profile" onClick={() => navigate("/profile")} className="max-w-[70px] sm:max-w-[130px] truncate font-mono text-xs font-medium text-slate-200">
              {user?.name || "Developer"}
            </button>
            <button
              type="button"
              onClick={logout}
              aria-label="Sign out of workplace"
              title="Sign out"
              className="ml-1 rounded p-1 text-slate-400 hover:bg-rose-500/15 hover:text-rose-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400 cursor-pointer"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      {/* Main Body Layout */}
      <div className="flex flex-1 min-h-0">
        {mobileMenuOpen && <button aria-label="Close navigation" onClick={() => setMobileMenuOpen(false)} className="fixed inset-0 top-14 z-30 bg-black/60 lg:hidden" />}
        {/* Sidebar Navigation & AI Coworker Roster */}
        <aside
          aria-label="Workplace navigation and AI coworkers"
          className={`${
            mobileMenuOpen
              ? "fixed inset-y-14 left-0 z-40 w-72 block"
              : "hidden lg:flex lg:w-64 lg:shrink-0"
          } flex-col justify-between border-r border-[#1E293B] bg-[#0F141C] p-3 overflow-y-auto`}
        >
          <div className="space-y-6">
            {/* Primary Navigation */}
            <nav aria-label="Primary sections" className="space-y-1">
              <p className="px-2.5 pb-1 font-mono text-[11px] font-semibold text-slate-400">
                Engineering Workspace
              </p>
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center justify-between rounded-lg px-2.5 py-2 text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 ${
                        isActive
                          ? "bg-[#151C28] text-emerald-400 border border-emerald-500/30"
                          : "text-slate-300 hover:bg-[#151C28]/70 hover:text-white border border-transparent"
                      }`
                    }
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>{item.label}</span>
                    </span>
                    <span className="font-mono text-[10px] text-slate-500"></span>
                  </NavLink>
                );
              })}
            </nav>

            {/* AI Coworkers Directory (Slack/Gather style direct channels) */}
            <div>
              <div className="flex items-center justify-between px-2.5 pb-1.5">
                <p className="font-mono text-[11px] font-semibold text-slate-400">
                  Your AI coworkers
                </p>
                <span className="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true" />
              </div>
              <div className="space-y-1">
                {AGENT_ROLES.map((role) => {
                  const agent = AGENT_DIRECTORY[role];
                  const isSelected =
                    activeRole === role &&
                    (location.pathname === "/chat" || location.pathname === "/voice");
                  return (
                    <button
                      key={role}
                      type="button"
                      onClick={() => openAgentChannel(role)}
                      aria-pressed={isSelected}
                      className={`w-full flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 cursor-pointer ${
                        isSelected
                          ? "bg-[#151C28] border border-[#334155] text-white"
                          : "hover:bg-[#151C28]/60 text-slate-300 border border-transparent"
                      }`}
                    >
                      <AgentAvatar role={role} size="sm" />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-1">
                          <span className="truncate font-mono text-xs font-semibold text-slate-100">
                            {agent.name}
                          </span>
                          <span
                            className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${agent.badgeBg} ${agent.badgeText}`}
                          >
                            {agent.role}
                          </span>
                        </div>
                        <p className="truncate text-[11px] text-slate-400">{agent.jobTitle}</p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Company Policy Footer Card */}
          <div className="mt-6 rounded-xl border border-[#1E293B] bg-[#0A0D12] p-3 text-xs">
            <div className="flex items-center gap-2 font-mono font-semibold text-slate-200">
              <Building2 className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              <span>Company Governance</span>
            </div>
            <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">
              Submit solutions via Text or PDF. Task completion requires both QA criteria verification and Senior Engineer approval on the latest attempt.
            </p>
            <div className="mt-2.5 flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setActiveRole("senior");
                  setMobileMenuOpen(false);
                  navigate("/voice");
                }}
                className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1.5 font-mono text-[11px] font-medium text-emerald-300 hover:bg-emerald-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 cursor-pointer"
              >
                <Mic className="h-3.5 w-3.5" aria-hidden="true" />
                Join Arabic Voice Room
              </button>
            </div>
          </div>
        </aside>

        {/* Main View Area */}
        <main
          id="main-workspace-content"
          className="flex-1 min-w-0 overflow-y-auto bg-[#0A0D12] p-4 sm:p-6 scroll-mt-16"
        >
          {children}
        </main>
      </div>
    </div>
  );
}

