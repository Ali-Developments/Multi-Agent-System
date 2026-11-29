import type { TaskEvaluation } from "../../types/api";
import { Badge, human } from "../shared/UI";

const numberFmt = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

export function Assessment({ value }: { value: TaskEvaluation }) {
  const categories = Object.entries(value.categories || {});

  return (
    <div className="assessment space-y-5">
      <div className="assessment-summary flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#1E293B] bg-[#0A0D12] p-4">
        <div className="flex items-center gap-4">
          <strong className="font-mono text-3xl font-bold text-emerald-400 tabular-nums">
            {value.aggregate == null ? "Unscored" : `${numberFmt.format(value.aggregate)}%`}
          </strong>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge>
                {value.critical_gate_passed
                  ? "Critical Gate Passed"
                  : value.status
                  ? human(value.status)
                  : "Revision Gate Active"}
              </Badge>
              <span className="font-mono text-xs text-slate-400 tabular-nums">
                Attempt #{value.evaluated_attempt_number || 1} · Req v
                {value.evaluated_requirements_version || 1}
              </span>
            </div>
            <p className="muted text-xs mt-1">
              Mode: {human(value.verification_mode)} · 6-Category Educational Rubric v
              {value.rubric_version || 1}
            </p>
          </div>
        </div>
      </div>

      <p className="notice">
        Document and static assessments reflect submitted evidence. They do not certify runtime functional correctness without executed sandbox tests.
      </p>

      <div className="score-rows divide-y divide-[#1E293B] rounded-xl border border-[#1E293B] bg-[#0A0D12] px-4">
        {categories.map(([name, item]) => {
          const scoreVal = item.score ?? 0;
          return (
            <div className="score-row py-3.5" key={name}>
              <div className="min-w-0 flex-1 pr-4">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="font-mono text-xs font-semibold text-slate-100 m-0">
                    {human(name)}
                  </h4>
                  <span className="font-mono text-[11px] text-slate-400 tabular-nums">
                    Weight {item.weight}% · {human(item.status)}
                  </span>
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#151C28]">
                  <div
                    className={`h-full rounded-full transition-transform duration-300 origin-left ${
                      item.score == null
                        ? "bg-slate-700"
                        : scoreVal >= 80
                        ? "bg-emerald-400"
                        : scoreVal >= 60
                        ? "bg-amber-400"
                        : "bg-rose-400"
                    }`}
                    style={{ width: `${item.score == null ? 0 : Math.min(scoreVal, 100)}%` }}
                  />
                </div>
                {item.evidence.length > 0 ? (
                  <p className="mt-1.5 truncate font-mono text-[11px] text-slate-400" translate="no">
                    Evidence ID: {item.evidence.join(", ")}
                  </p>
                ) : null}
              </div>
              <strong className="font-mono text-lg font-bold text-slate-100 tabular-nums">
                {item.score == null ? "—" : `${item.score}%`}
              </strong>
            </div>
          );
        })}
      </div>

      <div className="work-grid">
        <div className="rounded-xl border border-[#1E293B] bg-[#0A0D12] p-4">
          <h4 className="font-mono text-xs font-semibold text-emerald-400 m-0">
            Verified Strengths ({value.strengths?.length || 0})
          </h4>
          {value.strengths && value.strengths.length > 0 ? (
            <ul className="feedback-list text-xs text-slate-300">
              {value.strengths.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ul>
          ) : (
            <p className="muted text-xs mt-2">
              Strengths are recorded once acceptance criteria pass QA verification.
            </p>
          )}
        </div>

        <div className="rounded-xl border border-[#1E293B] bg-[#0A0D12] p-4">
          <h4 className="font-mono text-xs font-semibold text-amber-400 m-0">
            Actionable Next Steps &amp; Findings
          </h4>
          {(value.recommendations?.length ? value.recommendations : value.weaknesses)?.length ? (
            <ul className="feedback-list text-xs text-slate-300">
              {(value.recommendations?.length ? value.recommendations : value.weaknesses)!.map(
                (s, i) => (
                  <li key={i}>{s}</li>
                )
              )}
            </ul>
          ) : (
            <p className="muted text-xs mt-2">No blocking weaknesses remaining on this attempt.</p>
          )}
        </div>
      </div>
    </div>
  );
}
