import clsx from "clsx";
import type { HTMLAttributes, ReactNode } from "react";

interface PanelProps extends Omit<HTMLAttributes<HTMLElement>, "title"> {
  title?: ReactNode;
  /** Heading element for the title. Pick the level that fits the page outline. */
  headingLevel?: "h2" | "h3";
}

export function Panel({ title, headingLevel: Heading = "h2", className, children, ...rest }: PanelProps) {
  return (
    <section className={clsx("panel", className)} {...rest}>
      {title && <Heading className="t-title panel-title">{title}</Heading>}
      {children}
    </section>
  );
}
