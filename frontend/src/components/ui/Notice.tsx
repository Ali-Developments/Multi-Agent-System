import { CircleAlert, Inbox } from "lucide-react";
import type { ReactNode } from "react";

interface NoticeProps {
  title: string;
  children: ReactNode;
  action?: ReactNode;
}

export function EmptyPanel({ title, children, action }: NoticeProps) {
  return (
    <section className="panel notice">
      <div className="notice-head">
        <Inbox className="icon" aria-hidden="true" />
        <h2 className="t-title">{title}</h2>
      </div>
      <p>{children}</p>
      {action}
    </section>
  );
}

/** Error panel: says what went wrong and offers the way out. */
export function ErrorPanel({ title, children, action }: NoticeProps) {
  return (
    <section className="panel notice notice-error" role="alert">
      <div className="notice-head">
        <CircleAlert className="icon" aria-hidden="true" />
        <h2 className="t-title">{title}</h2>
      </div>
      <p>{children}</p>
      {action}
    </section>
  );
}
