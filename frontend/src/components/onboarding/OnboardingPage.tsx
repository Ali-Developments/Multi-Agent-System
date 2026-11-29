import { useState, type FormEvent } from "react";
import { useWorkspace } from "../../context/WorkspaceContext";
import { AGENT_DIRECTORY, AGENT_ROLES } from "../../design-system/tokens";
import { AgentAvatar } from "../shared/AgentAvatar";
import {
  Terminal,
  KeyRound,
  UserPlus,
  ArrowRight,
  Copy,
  Check,
  ShieldCheck,
  Cpu,
  Database,
  GitBranch,
  AlertCircle,
} from "lucide-react";

export function OnboardingPage() {
  const { loginWithToken, registerDeveloper, authError } = useWorkspace();
  const [mode, setMode] = useState<"register" | "token">("register");
  const [name, setName] = useState("");
  const [githubLogin, setGithubLogin] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("junior");
  const [focusArea, setFocusArea] = useState("backend_python");
  const [tokenInput, setTokenInput] = useState("");
  const [issuedToken, setIssuedToken] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const handleRegister = async (e: FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    if (!name.trim()) {
      setLocalError("Enter your developer display name to initialize your workstation.");
      return;
    }
    setIsSubmitting(true);
    try {
      const tok = await registerDeveloper({
        name: name.trim(),
        github_login: githubLogin.trim() || undefined,
        experience_level: experienceLevel,
        focus_area: focusArea,
      });
      setIssuedToken(tok);
    } catch (err) {
      setLocalError(
        err instanceof Error ? err.message : "Failed to initialize developer profile."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleTokenLogin = async (e: FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    if (!tokenInput.trim()) {
      setLocalError("Paste your issued application bearer token to resume your session.");
      return;
    }
    setIsSubmitting(true);
    try {
      await loginWithToken(tokenInput.trim());
    } catch (err) {
      setLocalError(
        err instanceof Error ? err.message : "Token authentication failed. Verify the token."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const copyToken = async () => {
    if (!issuedToken) return;
    await navigator.clipboard.writeText(issuedToken);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="min-h-screen bg-[#0A0D12] text-[#F8FAFC] flex flex-col justify-between">
      <header className="border-b border-[#1E293B] bg-[#0F141C]/80 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
              <Terminal className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <span className="font-mono text-sm font-bold tracking-tight text-slate-100" translate="no">
                Nile Software Systems
              </span>
              <span className="ml-2 rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[10px] font-medium text-emerald-400">
                WORKPLACE OS v0.3
              </span>
            </div>
          </div>
          <div className="hidden sm:flex items-center gap-4 font-mono text-xs text-slate-400">
            <span className="flex items-center gap-1.5">
              <Database className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              Real project context
            </span>
            <span className="flex items-center gap-1.5">
              <Cpu className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
              Text & Egyptian Arabic voice
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl grid-cols-1 gap-10 px-6 py-10 lg:grid-cols-12 lg:items-center">
        {/* Left column: Subject-Matter Hero & AI Coworker Roster */}
        <div className="order-2 lg:order-1 lg:col-span-7 space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#1E293B] bg-[#0F141C] px-3 py-1 font-mono text-xs text-slate-300">
            <span className="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true" />
            Virtual Engineering Company · Real Open-Source Codebases
          </div>

          <h1 className="font-mono text-2xl font-bold tracking-tight text-slate-50 sm:text-4xl text-balance">
            Step into your engineering workstation alongside four AI coworkers.
          </h1>

          <p className="max-w-2xl text-base leading-relaxed text-slate-300">
            Clarify domain requirements with the Client, receive bounded engineering tasks from your Project Manager, debug pinned GitHub repositories with your Senior Engineer in text or Egyptian Arabic voice, and submit Text or PDF solutions for evidence-based QA and rubric evaluation.
          </p>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {AGENT_ROLES.map((role) => {
              const agent = AGENT_DIRECTORY[role];
              return (
                <div
                  key={role}
                  className="rounded-xl border border-[#1E293B] bg-[#0F141C] p-3.5 flex items-start gap-3"
                >
                  <AgentAvatar role={role} size="md" />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-100">
                        {agent.name}
                      </span>
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${agent.badgeBorder} ${agent.badgeBg} ${agent.badgeText}`}
                      >
                        {agent.role.toUpperCase()}
                      </span>
                    </div>
                    <p className="text-xs font-medium text-slate-300 mt-0.5">
                      {agent.jobTitle} · <span className="text-slate-400">{agent.arabicTitle}</span>
                    </p>
                    <p className="mt-1 text-xs text-slate-400 line-clamp-2">
                      {agent.tagline}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-4 pt-2 font-mono text-xs text-slate-400">
            <span className="flex items-center gap-1.5">
              <GitBranch className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              Pinned GitHub Provenance (msiemens/tinydb, microblog, fastapi)
            </span>
            <span className="flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
              Submit your solution as text or PDF
            </span>
          </div>
        </div>

        {/* Right column: Authentication & Workstation Provisioning Card */}
        <div className="order-1 lg:order-2 lg:col-span-5">
          <div className="rounded-2xl border border-[#1E293B] bg-[#0F141C] p-6 shadow-2xl">
            <div className="mb-5 flex rounded-lg border border-[#1E293B] bg-[#0A0D12] p-1">
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setLocalError(null);
                }}
                aria-pressed={mode === "register"}
                className={`flex-1 flex items-center justify-center gap-2 rounded-md py-2 font-mono text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 ${
                  mode === "register"
                    ? "bg-[#151C28] text-slate-100 border border-[#334155]"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                Create your profile
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("token");
                  setLocalError(null);
                }}
                aria-pressed={mode === "token"}
                className={`flex-1 flex items-center justify-center gap-2 rounded-md py-2 font-mono text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 ${
                  mode === "token"
                    ? "bg-[#151C28] text-slate-100 border border-[#334155]"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                Resume workspace
              </button>
            </div>

            {localError || authError ? (
              <div
                role="alert"
                aria-live="polite"
                className="mb-4 flex items-start gap-2.5 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200"
              >
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" aria-hidden="true" />
                <div>
                  <p className="font-semibold">Authentication Issue</p>
                  <p className="mt-0.5 text-rose-300">{localError || authError}</p>
                </div>
              </div>
            ) : null}

            {issuedToken ? (
              <div
                aria-live="polite"
                className="mb-4 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3.5 text-xs"
              >
                <p className="font-mono font-semibold text-emerald-300">
                  Bearer Token Issued &amp; Stored
                </p>
                <p className="mt-1 text-slate-300">
                  Save your token for CLI or future browser sessions:
                </p>
                <div className="mt-2 flex items-center gap-2">
                  <code className="flex-1 truncate rounded bg-[#0A0D12] px-2.5 py-1.5 font-mono text-[11px] text-emerald-300 border border-emerald-500/30">
                    {issuedToken}
                  </code>
                  <button
                    type="button"
                    onClick={copyToken}
                    aria-label="Copy bearer token"
                    className="inline-flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/20 px-2.5 py-1.5 font-mono text-xs text-emerald-200 hover:bg-emerald-500/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                  >
                    {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                    {copied ? "Copied" : "Copy"}
                  </button>
                </div>
              </div>
            ) : null}

            {mode === "register" ? (
              <form onSubmit={handleRegister} className="space-y-4">
                <div>
                  <label
                    htmlFor="dev-name"
                    className="block font-mono text-xs font-medium text-slate-300"
                  >
                    Developer Display Name
                  </label>
                  <input
                    id="dev-name"
                    name="name"
                    type="text"
                    required
                    autoComplete="name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g., Ali Mostafa…"
                    className="mt-1.5 w-full rounded-lg border border-[#1E293B] bg-[#0A0D12] px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                  />
                </div>

                <div>
                  <label
                    htmlFor="dev-github"
                    className="block font-mono text-xs font-medium text-slate-300"
                  >
                    GitHub Username <span className="text-slate-500">(Optional)</span>
                  </label>
                  <input
                    id="dev-github"
                    name="github_login"
                    type="text"
                    autoComplete="username"
                    spellCheck={false}
                    value={githubLogin}
                    onChange={(e) => setGithubLogin(e.target.value)}
                    placeholder="e.g., Ali-Developments…"
                    className="mt-1.5 w-full rounded-lg border border-[#1E293B] bg-[#0A0D12] px-3 py-2 font-mono text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                  />
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="dev-level"
                      className="block font-mono text-xs font-medium text-slate-300"
                    >
                      Experience Track
                    </label>
                    <select
                      id="dev-level"
                      name="experience_level"
                      value={experienceLevel}
                      onChange={(e) => setExperienceLevel(e.target.value)}
                      className="mt-1.5 w-full rounded-lg border border-[#1E293B] bg-[#0A0D12] px-3 py-2 text-sm text-slate-100 focus:border-emerald-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                    >
                      <option value="junior" className="bg-[#0A0D12] text-slate-100">
                        Junior Engineer (L3)
                      </option>
                      <option value="mid" className="bg-[#0A0D12] text-slate-100">
                        Mid-Level Engineer (L4)
                      </option>
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="dev-focus"
                      className="block font-mono text-xs font-medium text-slate-300"
                    >
                      Primary Engineering Track
                    </label>
                    <select
                      id="dev-focus"
                      name="focus_area"
                      value={focusArea}
                      onChange={(e) => setFocusArea(e.target.value)}
                      className="mt-1.5 w-full rounded-lg border border-[#1E293B] bg-[#0A0D12] px-3 py-2 text-sm text-slate-100 focus:border-emerald-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                    >
                      <option value="backend_python" className="bg-[#0A0D12] text-slate-100">
                        Python Backend &amp; Storage
                      </option>
                      <option value="fullstack_fastapi" className="bg-[#0A0D12] text-slate-100">
                        FastAPI &amp; Web Systems
                      </option>
                    </select>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="mt-2 w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#22C55E] px-4 py-2.5 font-mono text-xs font-bold text-[#052E16] hover:bg-emerald-400 disabled:opacity-50 transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white cursor-pointer"
                >
                  {isSubmitting ? "Creating your profile…" : "Launch Virtual Workplace"}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
              </form>
            ) : (
              <form onSubmit={handleTokenLogin} className="space-y-4">
                <div>
                  <label
                    htmlFor="bearer-token"
                    className="block font-mono text-xs font-medium text-slate-300"
                  >
                    Application Bearer Token
                  </label>
                  <input
                    id="bearer-token"
                    name="bearer_token"
                    type="password"
                    required
                    autoComplete="current-password"
                    spellCheck={false}
                    value={tokenInput}
                    onChange={(e) => setTokenInput(e.target.value)}
                    placeholder="Paste token from scripts.create_user or previous session…"
                    className="mt-1.5 w-full rounded-lg border border-[#1E293B] bg-[#0A0D12] px-3 py-2 font-mono text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                  />
                  <p className="mt-1.5 text-xs text-slate-400">
                    Generated via <code className="font-mono text-slate-300">python -m scripts.create_user</code> or the Create your profile tab.
                  </p>
                </div>

                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#22C55E] px-4 py-2.5 font-mono text-xs font-bold text-[#052E16] hover:bg-emerald-400 disabled:opacity-50 transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white cursor-pointer"
                >
                  {isSubmitting ? "Verifying Token…" : "Authenticate & Enter Workspace"}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
              </form>
            )}
          </div>
        </div>
      </main>

      <footer className="border-t border-[#1E293B] bg-[#0F141C]/50 py-4 text-center font-mono text-xs text-slate-500">
        Nile Software Systems · Agentic AI Virtual Software Workplace Simulator · AI Summit 2026
      </footer>
    </div>
  );
}

