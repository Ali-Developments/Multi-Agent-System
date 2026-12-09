import { Menu } from "lucide-react";
import { currentTicket, useTickets } from "../../lib/tickets";
import { Wordmark } from "./Wordmark";

/** Mobile header: opens the navigation drawer. Hidden on desktop, where the sidebar is always there. */
export function TopBar({
  onOpenNav,
  menuButtonRef,
}: {
  onOpenNav: () => void;
  menuButtonRef: React.RefObject<HTMLButtonElement | null>;
}) {
  const ticket = currentTicket(useTickets().data);
  return (
    <header className="topbar">
      <button ref={menuButtonRef} type="button" className="icon-button" aria-label="Open navigation" data-tour="menu" onClick={onOpenNav}>
        <Menu className="icon" aria-hidden="true" />
      </button>
      <Wordmark to="/home" />
      {ticket && <span className="topbar-title">{ticket.title}</span>}
    </header>
  );
}
