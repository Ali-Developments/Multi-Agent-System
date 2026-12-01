import clsx from "clsx";
import type { ReactNode } from "react";

export interface TitleBlockCell {
  label: string;
  value: ReactNode;
  mono?: boolean;
  /** Spans the full width of the block. */
  wide?: boolean;
}

/**
 * The drawing title block: a ruled grid of labelled cells, as in the corner of an engineering drawing.
 * Used for the facts of a ticket. Labels are mono, values are sans unless they are identifiers.
 */
export function TitleBlock({ cells, className }: { cells: TitleBlockCell[]; className?: string }) {
  return (
    <dl className={clsx("titleblock", className)}>
      {cells.map((cell) => (
        <div key={cell.label} className={clsx("titleblock-cell", cell.wide && "titleblock-wide")}>
          <dt className="titleblock-label">{cell.label}</dt>
          <dd className={clsx("titleblock-value", cell.mono && "mono")}>{cell.value}</dd>
        </div>
      ))}
    </dl>
  );
}
