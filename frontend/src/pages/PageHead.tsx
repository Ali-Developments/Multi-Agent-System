import type { ReactNode } from "react";

export function PageHead({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="page-head">
      <h1 className="t-headline">{title}</h1>
      {children && <p className="muted measure">{children}</p>}
    </header>
  );
}
