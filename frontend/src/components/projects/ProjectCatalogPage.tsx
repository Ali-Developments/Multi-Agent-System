import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useWorkspace } from "../../context/WorkspaceContext";
import {
  FolderGit2,
  GitCommit,
  ExternalLink,
  CheckCircle2,
  Play,
  Clock,
  ShieldCheck,
  Code2,
  Sparkles,
  BookOpen,
} from "lucide-react";

export function ProjectCatalogPage() {
  const {
    projects,
    isCatalogLoading,
    scenarios,
    sessions,
    activeSessionId,
    setActiveSessionId,
    startScenarioSession,
  } = useWorkspace();
  const navigate = useNavigate();
  const [selectedProjectId, setSelectedProjectId] = useState<string>("all");
  const [launchingScenarioId, setLaunchingScenarioId] = useState<string | null>(null);
  const [launchError, setLaunchError] = useState<string | null>(null);

  const filteredScenarios =
    selectedProjectId === "all"
      ? scenarios
      : scenarios.filter((s) => s.project_id === selectedProjectId);

  const handleLaunchScenario = async (scenarioId: string) => {
    setLaunchError(null);
    setLaunchingScenarioId(scenarioId);
    try {
      await startScenarioSession(scenarioId);
      navigate("/");
    } catch (err) {
      setLaunchError(
        err instanceof Error ? err.message : "Failed to initialize scenario session."
      );
    } finally {
      setLaunchingScenarioId(null);
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      {isCatalogLoading && <p role="status" className="notice">Loading projects and validated scenarios…</p>}
      {/* Page Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-[#1E293B] pb-5 sm:flex-row sm:items-end">
        <div>
          <div className="inline-flex items-center gap-2 font-mono text-xs text-emerald-400">
            <FolderGit2 className="h-4 w-4" aria-hidden="true" />
            <span>Read-Only GitHub Provenance Catalog</span>
          </div>
          <h1 className="mt-1 font-mono text-2xl font-bold tracking-tight text-slate-50">
            Engineering Repositories &amp; Validated Scenarios
          </h1>
          <p className="mt-1 max-w-3xl text-sm text-slate-400">
            Every training scenario is anchored to an immutable upstream GitHub commit SHA and verified in an isolated container runner. Select a project to inspect its provenance or launch an active engineering session.
          </p>
        </div>
        <div className="flex items-center gap-2 font-mono text-xs text-slate-400 tabular-nums">
          <span className="rounded-lg border border-[#1E293B] bg-[#0F141C] px-3 py-1.5">
            {projects.length} Repositories
          </span>
          <span className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-emerald-300">
            {scenarios.length} Validated Scenarios
          </span>
        </div>
      </div>

      {launchError ? (
        <div
          role="alert"
          aria-live="polite"
          className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-xs text-rose-200"
        >
          <p className="font-mono font-semibold">Scenario Launch Failed</p>
          <p className="mt-1">{launchError}</p>
        </div>
      ) : null}

      {/* Imported GitHub Repositories Grid */}
      <section aria-labelledby="repositories-heading" className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 id="repositories-heading" className="font-mono text-sm font-semibold text-slate-200">
            Imported Open-Source Codebases
          </h2>
          {selectedProjectId !== "all" ? (
            <button
              type="button"
              onClick={() => setSelectedProjectId("all")}
              className="font-mono text-xs text-emerald-400 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 cursor-pointer"
            >
              Show all repositories
            </button>
          ) : null}
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {projects.map((proj) => {
            const isSelected = selectedProjectId === proj.id;
            const isValidated = proj.baseline_validation_status === "passed";
            const projectScenarios = scenarios.filter((s) => s.project_id === proj.id);

            return (
              <div
                key={proj.id}
                className={`flex flex-col justify-between rounded-xl border p-5 transition-colors duration-150 ${
                  isSelected
                    ? "border-emerald-500/60 bg-[#151C28]"
                    : "border-[#1E293B] bg-[#0F141C] hover:border-slate-700"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <Code2 className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
                        <h3
                          className="truncate font-mono text-sm font-bold text-slate-100"
                          translate="no"
                        >
                          {proj.repository}
                        </h3>
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-2 font-mono text-[11px] text-slate-400">
                        <span className="rounded border border-slate-700 bg-slate-800/70 px-1.5 py-0.5 text-slate-300">
                          {proj.license} License
                        </span>
                        <span className="flex items-center gap-1" translate="no">
                          <GitCommit className="h-3 w-3 text-slate-500" aria-hidden="true" />
                          {proj.base_commit_sha?.slice(0, 10)}
                        </span>
                      </div>
                    </div>

                    <span
                      className={`shrink-0 rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold ${
                        isValidated
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                      }`}
                    >
                      {isValidated ? "BASELINE PASSED" : "CATALOG CANDIDATE"}
                    </span>
                  </div>

                  <p className="mt-3 text-xs leading-relaxed text-slate-300">
                    {proj.description}
                  </p>

                  {/* Languages & Baseline Test Evidence */}
                  <div className="mt-4 flex flex-wrap gap-1.5">
                    {(proj.languages || []).map((lang) => (
                      <span
                        key={lang}
                        className="rounded bg-[#0A0D12] px-2 py-0.5 font-mono text-[11px] text-slate-300 border border-[#1E293B]"
                      >
                        {lang}
                      </span>
                    ))}
                  </div>

                  {proj.baseline_result?.counts ? (
                    <div className="mt-4 rounded-lg border border-emerald-500/20 bg-[#0A0D12] p-2.5 font-mono text-[11px] text-slate-300 tabular-nums">
                      <div className="flex items-center justify-between">
                        <span className="text-emerald-400 flex items-center gap-1">
                          <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                          Isolated Docker Suite
                        </span>
                        <span>{proj.baseline_result.duration_seconds}s</span>
                      </div>
                      <p className="mt-1 text-slate-400">
                        {proj.baseline_result.counts.tests} tests executed ·{" "}
                        {proj.baseline_result.counts.failures} failures ·{" "}
                        {proj.baseline_result.counts.errors} errors
                      </p>
                    </div>
                  ) : (
                    <div className="mt-4 rounded-lg border border-[#1E293B] bg-[#0A0D12] p-2.5 font-mono text-[11px] text-slate-400">
                      <p>{proj.provenance}</p>
                    </div>
                  )}
                </div>

                <div className="mt-5 flex items-center justify-between gap-2 border-t border-[#1E293B] pt-3">
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedProjectId(isSelected ? "all" : proj.id)
                    }
                    aria-pressed={isSelected}
                    className="rounded-lg border border-[#1E293B] bg-[#151C28] px-3 py-1.5 font-mono text-xs text-slate-200 hover:border-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 cursor-pointer"
                  >
                    {isSelected
                      ? "Showing Scenarios"
                      : `Filter Scenarios (${projectScenarios.length})`}
                  </button>

                  <a
                    href={proj.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-mono text-xs text-slate-400 hover:text-emerald-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                  >
                    <span>GitHub</span>
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Validated Scenarios Section */}
      <section aria-labelledby="scenarios-heading" className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 id="scenarios-heading" className="font-mono text-sm font-semibold text-slate-200">
              Validated Engineering Scenarios
            </h2>
            <p className="text-xs text-slate-400">
              Start a new simulation session or switch to an existing session for any scenario below.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {filteredScenarios.map((scen) => {
            const ctx = scen.context;
            const existingSession = sessions.find((s) => s.scenario_id === scen.id);
            const isLaunching = launchingScenarioId === scen.id;

            return (
              <div
                key={scen.id}
                className="flex flex-col justify-between rounded-xl border border-[#1E293B] bg-[#0F141C] p-5 hover:border-slate-700 transition-colors duration-150"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-sky-300">
                      {ctx.task_category} · {ctx.difficulty}
                    </span>
                    <span className="flex items-center gap-1 font-mono text-xs text-slate-400 tabular-nums">
                      <Clock className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
                      ~{ctx.estimated_minutes} min
                    </span>
                  </div>

                  <h3 className="font-mono text-base font-bold text-slate-100">
                    {scen.title}
                  </h3>

                  <p className="text-xs leading-relaxed text-slate-300">
                    {ctx.business_context}
                  </p>

                  {/* Acceptance Criteria Preview */}
                  <div className="rounded-lg border border-[#1E293B] bg-[#0A0D12] p-3 space-y-1.5">
                    <p className="font-mono text-[11px] font-semibold text-slate-300">
                      Acceptance Criteria ({ctx.acceptance_criteria?.length || 0})
                    </p>
                    <ul className="space-y-1 text-xs text-slate-400">
                      {(ctx.acceptance_criteria || []).map((crit) => (
                        <li key={crit} className="flex items-start gap-1.5">
                          <CheckCircle2
                            className="h-3.5 w-3.5 shrink-0 text-emerald-400 mt-0.5"
                            aria-hidden="true"
                          />
                          <span>{crit}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* Expected Skills */}
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {(ctx.expected_skills || []).map((skill) => (
                      <span
                        key={skill}
                        className="inline-flex items-center gap-1 rounded bg-[#151C28] px-2 py-0.5 font-mono text-[11px] text-slate-300 border border-[#1E293B]"
                      >
                        <Sparkles className="h-2.5 w-2.5 text-emerald-400" aria-hidden="true" />
                        {skill}
                      </span>
                    ))}
                  </div>

                  {ctx.source_provenance?.source_url ? (
                    <div className="pt-1">
                      <a
                        href={ctx.source_provenance.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 font-mono text-[11px] text-slate-400 hover:text-emerald-400"
                      >
                        <BookOpen className="h-3 w-3" aria-hidden="true" />
                        <span>Inspect pinned target module on GitHub</span>
                        <ExternalLink className="h-2.5 w-2.5" aria-hidden="true" />
                      </a>
                    </div>
                  ) : null}
                </div>

                <div className="mt-5 flex flex-col gap-2 border-t border-[#1E293B] pt-4">
                  <button
                    type="button"
                    disabled={!!launchingScenarioId}
                    onClick={() => handleLaunchScenario(scen.id)}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#22C55E] px-3.5 py-2 font-mono text-xs font-bold text-[#052E16] hover:bg-emerald-400 disabled:opacity-50 transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white cursor-pointer"
                  >
                    <Play className="h-3.5 w-3.5" aria-hidden="true" />
                    {isLaunching
                      ? "Onboarding Client & PM Agents…"
                      : "Start New Simulation Session"}
                  </button>

                  {existingSession ? (
                    <button
                      type="button"
                      onClick={() => {
                        setActiveSessionId(existingSession.id);
                        navigate("/");
                      }}
                      className={`w-full rounded-lg border px-3 py-1.5 font-mono text-xs transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 cursor-pointer ${
                        activeSessionId === existingSession.id
                          ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                          : "border-[#1E293B] bg-[#151C28] text-slate-300 hover:text-white"
                      }`}
                    >
                      {activeSessionId === existingSession.id
                        ? "Active Session · Open Task Workspace"
                        : `Resume Existing Session (${existingSession.latest_task_status})`}
                    </button>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

