import { ArrowRight, Check, Circle, CircleAlert, LoaderCircle } from "lucide-react";
import { STATUS_LABEL } from "../../lib/tickets";
import type { TicketStatus as Status } from "../../types/tickets";

const ICONS: Record<Status, typeof Check> = {
  not_started: Circle,
  setting_up: LoaderCircle,
  setup_failed: CircleAlert,
  ready: ArrowRight,
  in_progress: ArrowRight,
  completed: Check,
};

/** A ticket's status as plain text with an icon. Only a failure takes a status color. */
export function TicketStatusText({ status }: { status: Status }) {
  const Icon = ICONS[status];
  return (
    <span className="status" data-status={status}>
      <Icon className="icon" aria-hidden="true" />
      {STATUS_LABEL[status]}
    </span>
  );
}
