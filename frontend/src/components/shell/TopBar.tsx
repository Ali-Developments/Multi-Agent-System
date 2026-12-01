import { Menu, Moon, Sun } from "lucide-react";
import { Link } from "react-router-dom";
import { currentTicket, useTickets } from "../../lib/tickets";
import { useTheme } from "../../lib/theme";
import { TicketStatusText } from "../ui";
import { Wordmark } from "./Wordmark";

function ThemeSwitch() {
  const { theme, toggle } = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button type="button" className="icon-button" onClick={toggle} aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}>
      {theme === "dark" ? <Sun className="icon" aria-hidden="true" /> : <Moon className="icon" aria-hidden="true" />}
    </button>
  );
}

/** The ticket you are on, wherever you are in the app. */
function CurrentTicket() {
  const tickets = useTickets();
  const ticket = currentTicket(tickets.data);
  if (!ticket) {
    return (
      <p className="current-ticket">
        <span className="current-label">Current ticket</span>
        <span className="current-empty">
          None yet. <Link to="/tickets">Pick a ticket</Link>
        </span>
      </p>
    );
  }
  return (
    <p className="current-ticket">
      <span className="current-label">Current ticket</span>
      <Link className="current-title" to={`/tickets/${ticket.id}/setup`}>
        {ticket.key && <span className="mono current-key">{ticket.key}</span>}
        {ticket.title}
      </Link>
      <TicketStatusText status={ticket.status} />
    </p>
  );
}

export function TopBar({
  navOpen,
  onToggleNav,
  menuButtonRef,
}: {
  navOpen: boolean;
  onToggleNav: () => void;
  menuButtonRef: React.RefObject<HTMLButtonElement | null>;
}) {
  return (
    <header className="topbar">
      <button
        ref={menuButtonRef}
        type="button"
        className="icon-button topbar-menu"
        aria-label="Open navigation"
        aria-expanded={navOpen}
        aria-controls="sidenav"
        onClick={onToggleNav}
      >
        <Menu className="icon" aria-hidden="true" />
      </button>
      <Wordmark className="topbar-brand" to="/home" />
      <CurrentTicket />
      <ThemeSwitch />
    </header>
  );
}
