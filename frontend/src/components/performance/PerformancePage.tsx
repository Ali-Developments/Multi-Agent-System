import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
} from "recharts";
import { api } from "../../lib/api";
import { useWorkspace } from "../../context/WorkspaceContext";
import { Heading, ErrorNotice, Badge, human } from "../shared/UI";
import { Assessment } from "./Assessment";

const dateTimeFmt = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

export default function PerformancePage() {
  const { token, scenarios } = useWorkspace();
  const data = useQuery({
    queryKey: ["performance", token],
    queryFn: async () => {
      const [history, skills, recommendations] = await Promise.all([
        api.listMyEvaluations(),
        api.listMySkills(),
        api.getRecommendations(),
      ]);
      return { history, skills, recommendations };
    },
  });

  const chartData = (data.data?.skills || []).map((s) => ({
    name: human(s.skill),
    score: typeof s.evidence.score === "number" ? s.evidence.score : 0,
    status: s.evidence.status || "observed",
  }));

  return (
    <div className="page-stack">
      <Heading
        eyebrow="DEVELOPER GROWTH & EVIDENCE"
        title="Your work, backed by verifiable evidence."
      >
        Review demonstrated engineering skills, rubric breakdowns across submission attempts, and rule-based scenario recommendations.
      </Heading>
      <ErrorNotice error={data.error} />
      {data.isLoading && <p role="status">Loading your assessments…</p>}

      <div className="work-grid">
        <section className="panel">
          <div className="section-title">
            <h2>Skill profile matrix</h2>
            <Badge>{data.data?.skills.length || 0} recorded skills</Badge>
          </div>
          <div className="skill-grid">
            {data.data?.skills.map((s) => (
              <article
                key={s.skill}
                className="rounded-lg border border-[#1E293B] bg-[#0A0D12] p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-mono text-xs font-semibold text-slate-100">
                    {human(s.skill)}
                  </h3>
                  <strong className="font-mono text-sm font-bold text-emerald-400 tabular-nums">
                    {s.evidence.score != null ? `${s.evidence.score}%` : "—"}
                  </strong>
                </div>
                <p className="muted text-xs mt-1">
                  {human(s.evidence.status)} · {human(s.evidence.confidence)}
                </p>
                <small
                  className="block mt-1.5 font-mono text-[11px] text-slate-500"
                  translate="no"
                >
                  Evidence {s.evidence.evaluation_id?.slice(0, 8) || "pending"}
                </small>
              </article>
            ))}
          </div>
          {!data.isLoading && !data.data?.skills.length && (
            <p className="muted text-sm">
              Submit an assignment to build a skill profile from actual QA and Senior Engineer review evidence.
            </p>
          )}
        </section>

        <section className="panel">
          <div className="section-title">
            <h2>Observed rubric distribution</h2>
            <Badge>Recharts Telemetry</Badge>
          </div>
          {chartData.length > 0 ? (
            <div className="h-64 w-full" aria-label="Skill score bar chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={chartData}
                  layout="vertical"
                  margin={{ top: 4, right: 20, left: 16, bottom: 4 }}
                >
                  <CartesianGrid stroke="#1E293B" strokeDasharray="3 3" horizontal={false} />
                  <XAxis
                    type="number"
                    domain={[0, 100]}
                    tick={{ fill: "#94A3B8", fontSize: 11 }}
                    stroke="#334155"
                  />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={135}
                    tick={{ fill: "#E2E8F0", fontSize: 11 }}
                    stroke="#334155"
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0F141C",
                      borderColor: "#334155",
                      borderRadius: "8px",
                      fontSize: "12px",
                      color: "#F8FAFC",
                    }}
                  />
                  <Bar dataKey="score" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                    {chartData.map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={entry.score >= 80 ? "#22C55E" : entry.score >= 60 ? "#F59E0B" : "#F43F5E"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="empty-state py-10">
              <p className="text-sm">
                Chart renders only when real evaluation evidence is persisted in PostgreSQL. No scores are fabricated.
              </p>
            </div>
          )}
        </section>
      </div>

      <section className="space-y-4">
        <h2 className="font-mono text-base font-semibold text-slate-100">
          Assessment history ({data.data?.history.length || 0})
        </h2>
        {data.data?.history.map((e, index) => (
          <details className="panel" key={e.id} open={index === 0}>
            <summary>
              <span className="font-mono text-sm font-semibold text-slate-100">
                {e.task_title} ({e.submission_type})
              </span>
              <Badge>
                Attempt #{e.attempt_number} · {human(e.task_status)}
              </Badge>
            </summary>
            <p className="muted text-xs my-3 tabular-nums">
              {dateTimeFmt.format(new Date(e.created_at))} · {e.scenario_title}
            </p>
            <Assessment value={e.assessment} />
          </details>
        ))}
        {!data.isLoading && !data.data?.history.length && (
          <div className="panel empty-state">
            <h3>No assessments yet</h3>
            <p>Your first review will appear here with its supporting evidence.</p>
            <Link to="/" className="button primary">
              Go to your assignment
            </Link>
          </div>
        )}
      </section>

      <section className="panel">
        <div className="section-title">
          <h3>Recommended next scenarios</h3>
          <Badge>Rule-based progression</Badge>
        </div>
        <p className="muted text-sm my-2">{data.data?.recommendations.rule}</p>
        <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
          {data.data?.recommendations.scenario_ids.map((id) => {
            const matched = scenarios.find((s) => s.id === id);
            return (
              <div
                key={id}
                className="rounded-lg border border-[#1E293B] bg-[#0A0D12] p-3 text-xs"
              >
                <p className="font-mono font-semibold text-slate-100">
                  {matched?.title || id}
                </p>
                {matched ? (
                  <p className="mt-1 text-slate-400 line-clamp-2">
                    {matched.context.business_context}
                  </p>
                ) : null}
              </div>
            );
          })}
        </div>
        <div className="mt-4">
          <Link to="/projects" className="text-link">
            Browse available scenarios ↗
          </Link>
        </div>
      </section>
    </div>
  );
}
