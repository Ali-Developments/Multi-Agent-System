import { ArrowRight, Check, Circle } from "lucide-react";

export const PIPELINE_STAGES = ["Request review", "Tests", "Code review", "Merge", "Done"] as const;

export type StageIndex = 0 | 1 | 2 | 3 | 4;

/**
 * Five-stage pipeline. `current` is the stage in progress; earlier stages are done,
 * later ones pending. Pass `null` before the ticket has started (all pending), or
 * 5 once everything is finished (all done).
 */
export function Pipeline({
  current,
  stages = PIPELINE_STAGES,
}: {
  current: StageIndex | 5 | null;
  stages?: readonly string[];
}) {
  return (
    <ol className="pipeline" aria-label="Review pipeline">
      {stages.map((name, index) => {
        const state =
          current === null || index > current ? "pending" : current === index ? "current" : "done";
        const Icon = state === "done" ? Check : state === "current" ? ArrowRight : Circle;
        const text = state === "done" ? "Done" : state === "current" ? "Current" : "Pending";
        return (
          <li
            key={name}
            className={`stage stage-${state}`}
            aria-current={state === "current" ? "step" : undefined}
          >
            <span className="stage-num">{String(index + 1).padStart(2, "0")}</span>
            <span className="stage-name">{name}</span>
            <span className="stage-state">
              <Icon className="icon" aria-hidden="true" strokeWidth={2.25} />
              {text}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
