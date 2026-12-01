import { useQueryClient } from "@tanstack/react-query";
import { ChartColumn, House, LogOut, Ticket, UserRound, X } from "lucide-react";
import { useEffect, useRef } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { setStoredToken } from "../../lib/api";
import { useMe } from "../../lib/auth";
import { Wordmark } from "./Wordmark";

const NAV = [
  { to: "/home", label: "My work", Icon: House },
  { to: "/tickets", label: "Tickets", Icon: Ticket },
  { to: "/performance", label: "Performance", Icon: ChartColumn },
  { to: "/profile", label: "Profile", Icon: UserRound },
] as const;

function Account() {
  const me = useMe();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const login = me.data?.github_login;
  const name = me.data?.name ?? "";
  return (
    <div className="sidenav-account">
      <span className="account-mark" aria-hidden="true">
        {(name || login || "?").charAt(0).toUpperCase()}
      </span>
      <span className="account-text">
        <span className="account-name">{name || "Signed in"}</span>
        {login && <span className="account-login mono">@{login}</span>}
      </span>
      <button
        type="button"
        className="icon-button"
        aria-label="Sign out"
        title="Sign out"
        onClick={() => {
          setStoredToken("");
          queryClient.clear();
          navigate("/sign-in", { replace: true });
        }}
      >
        <LogOut className="icon" aria-hidden="true" />
      </button>
    </div>
  );
}

/**
 * Left column: navigation and your account.
 * Below 1024px it is a drawer that closes on Escape, scrim click or choosing a page, and keeps Tab inside.
 */
export function SideNav({ open, onClose }: { open: boolean; onClose: () => void }) {
  const nav = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!open) return;
    nav.current?.querySelector<HTMLElement>("a[href], button")?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
        return;
      }
      if (event.key !== "Tab" || !nav.current) return;
      const items = Array.from(nav.current.querySelectorAll<HTMLElement>("a[href], button"));
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <>
      {open && <div className="scrim" onClick={onClose} aria-hidden="true" />}
      <aside id="sidenav" className="sidenav" data-open={open} ref={nav} aria-label="Workspace">
        <div className="sidenav-head">
          <Wordmark to="/home" />
          <button type="button" className="icon-button drawer-close" aria-label="Close navigation" onClick={onClose}>
            <X className="icon" aria-hidden="true" />
          </button>
        </div>

        <nav aria-label="Primary" className="sidenav-section">
          <ul className="nav-list">
            {NAV.map(({ to, label, Icon }) => (
              <li key={to}>
                <NavLink to={to} className="nav-link" onClick={onClose}>
                  <Icon className="icon" aria-hidden="true" />
                  {label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <Account />
      </aside>
    </>
  );
}
