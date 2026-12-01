import { Bug, CheckSquare, Lightbulb } from "lucide-react";

const TYPES: Record<string, { label: string; Icon: typeof Bug }> = {
  bug: { label: "Bug", Icon: Bug },
  feature: { label: "Feature", Icon: Lightbulb },
};

/** Issue type, as in a Jira row: an icon with its name. Neutral ink; color is reserved for people and verdicts. */
export function TicketType({ category, iconOnly = false }: { category: string | null; iconOnly?: boolean }) {
  const type = (category && TYPES[category]) || { label: category ? category.charAt(0).toUpperCase() + category.slice(1) : "Task", Icon: CheckSquare };
  const { Icon, label } = type;
  return (
    <span className="ticket-type" title={label}>
      <Icon className="icon" aria-hidden="true" />
      <span className={iconOnly ? "sr-only" : undefined}>{label}</span>
    </span>
  );
}
