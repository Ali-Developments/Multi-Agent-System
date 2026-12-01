import { Check, Circle, Pencil, X } from "lucide-react";
import type { ReactNode } from "react";

export type VerdictKind = "pass" | "changes" | "fail" | "pending";

const VERDICTS: Record<VerdictKind, { label: string; Icon: typeof Check }> = {
  pass: { label: "Passed", Icon: Check },
  changes: { label: "Changes requested", Icon: Pencil },
  fail: { label: "Not passed", Icon: X },
  pending: { label: "Not run yet", Icon: Circle },
};

/** Verdict: plain colored text with an icon. No background, border or pill. */
export function Verdict({ kind, label }: { kind: VerdictKind; label?: string }) {
  const { label: defaultLabel, Icon } = VERDICTS[kind];
  return (
    <span className={`verdict verdict-${kind}`}>
      <Icon className="icon" aria-hidden="true" strokeWidth={2.25} />
      {label ?? defaultLabel}
    </span>
  );
}

/** One line of a checklist: verdict icon, then the check's own label. */
export function CheckRow({
  kind,
  label,
  detail,
  children,
}: {
  kind: VerdictKind;
  label: string;
  detail?: string;
  children?: ReactNode;
}) {
  const { label: stateLabel, Icon } = VERDICTS[kind];
  return (
    <li className={`check-row verdict-${kind}`}>
      <Icon className="icon" aria-hidden="true" strokeWidth={2.25} />
      <div className="check-row-body">
        <span>
          <span className="sr-only">{stateLabel}: </span>
          {label}
        </span>
        {detail && <span className="check-row-detail">{detail}</span>}
        {children}
      </div>
    </li>
  );
}

export function CheckList({ children, label }: { children: ReactNode; label: string }) {
  return (
    <ul className="check-list" aria-label={label}>
      {children}
    </ul>
  );
}
