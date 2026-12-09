import * as Menu from "@radix-ui/react-dropdown-menu";
import { useQueryClient } from "@tanstack/react-query";
import {
  ChartColumn,
  Check,
  ChevronsUpDown,
  Compass,
  House,
  LogOut,
  Moon,
  PanelLeft,
  Sun,
  Ticket,
  UserRound,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import type { ReactElement } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { setStoredToken } from "../../lib/api";
import { useMe } from "../../lib/auth";
import { useSoundSetting } from "../../lib/sound";
import { useTourLauncher } from "../../lib/tour";
import { useTheme } from "../../lib/theme";
import { currentTicket, useTickets } from "../../lib/tickets";
import { TicketStatusText } from "../ui";
import { Tooltip } from "../ui/Tooltip";
import { Wordmark } from "./Wordmark";

const NAV = [
  { to: "/home", label: "My work", Icon: House },
  { to: "/tickets", label: "Tickets", Icon: Ticket },
  { to: "/performance", label: "Performance", Icon: ChartColumn },
  { to: "/profile", label: "Profile", Icon: UserRound },
] as const;

function Account({ collapsed }: { collapsed: boolean }) {
  const me = useMe();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { theme, toggle: toggleTheme } = useTheme();
  const sound = useSoundSetting();
  const launchTour = useTourLauncher();
  const login = me.data?.github_login;
  const name = me.data?.name ?? "";

  return (
    <div className="sidenav-account">
      <Menu.Root>
        <Menu.Trigger asChild>
          <button type="button" className="account-row account-trigger" aria-label="Account menu" data-tour="account">
            <span className="account-mark" aria-hidden="true">
              {(name || login || "?").charAt(0).toUpperCase()}
            </span>
            <span className="account-text">
              <span className="account-name">{name || "Signed in"}</span>
              {login && <span className="account-login mono">@{login}</span>}
            </span>
            {!collapsed && <ChevronsUpDown className="icon account-chevron" aria-hidden="true" />}
          </button>
        </Menu.Trigger>
        <Menu.Portal>
          <Menu.Content className="menu" side={collapsed ? "right" : "top"} align="start" sideOffset={8} collisionPadding={12}>
            <Menu.Item className="menu-item" onSelect={() => navigate("/profile")}>
              <UserRound className="icon" aria-hidden="true" />
              Profile
            </Menu.Item>
            <Menu.Item className="menu-item" onSelect={() => window.setTimeout(launchTour, 150)}>
              <Compass className="icon" aria-hidden="true" />
              Take the tour
            </Menu.Item>
            <Menu.Separator className="menu-sep" />
            <Menu.CheckboxItem className="menu-item" checked={theme === "dark"} onCheckedChange={toggleTheme}>
              {theme === "dark" ? <Moon className="icon" aria-hidden="true" /> : <Sun className="icon" aria-hidden="true" />}
              Dark theme
              <Menu.ItemIndicator className="menu-indicator">
                <Check className="icon" aria-hidden="true" />
              </Menu.ItemIndicator>
            </Menu.CheckboxItem>
            <Menu.CheckboxItem className="menu-item" checked={sound.enabled} onCheckedChange={sound.toggle}>
              {sound.enabled ? <Volume2 className="icon" aria-hidden="true" /> : <VolumeX className="icon" aria-hidden="true" />}
              Sound effects
              <Menu.ItemIndicator className="menu-indicator">
                <Check className="icon" aria-hidden="true" />
              </Menu.ItemIndicator>
            </Menu.CheckboxItem>
            <Menu.Separator className="menu-sep" />
            <Menu.Item
              className="menu-item"
              onSelect={() => {
                setStoredToken("");
                queryClient.clear();
                navigate("/sign-in", { replace: true });
              }}
            >
              <LogOut className="icon" aria-hidden="true" />
              Sign out
            </Menu.Item>
          </Menu.Content>
        </Menu.Portal>
      </Menu.Root>
    </div>
  );
}

function CurrentTicket({ onNavigate }: { onNavigate: () => void }) {
  const tickets = useTickets();
  const ticket = currentTicket(tickets.data);
  if (!ticket) return null;
  return (
    <>
      <p className="sidenav-label">Current ticket</p>
      <Link className="current-card" data-tour="current-ticket" to={`/tickets/${ticket.id}/setup`} onClick={onNavigate}>
        <span className="current-title">{ticket.title}</span>
        <span className="current-meta">
          {ticket.key && <span className="ticket-key mono">{ticket.key}</span>}
          <TicketStatusText status={ticket.status} />
        </span>
      </Link>
    </>
  );
}

function NavItem({ to, label, Icon, collapsed, onNavigate }: { to: string; label: string; Icon: typeof House; collapsed: boolean; onNavigate: () => void }) {
  const link: ReactElement = (
    <NavLink to={to} className="nav-link" data-tour={`nav-${to.slice(1)}`} onClick={onNavigate} aria-label={collapsed ? label : undefined}>
      <Icon className="icon" aria-hidden="true" />
      <span className="nav-text">{label}</span>
    </NavLink>
  );
  return <li>{collapsed ? <Tooltip label={label} side="right">{link}</Tooltip> : link}</li>;
}

/**
 * Left column: wordmark, navigation, the ticket you are on and your account.
 * On desktop it is a column that can shrink to an icon rail; below 1024px AppShell shows it in a Radix dialog drawer.
 */
export function SideNav({
  collapsed = false,
  onToggleCollapse,
  onClose,
  drawer = false,
}: {
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  onClose: () => void;
  drawer?: boolean;
}) {
  return (
    <>
      <div className="sidenav-head">
        <Wordmark to="/home" />
        {drawer ? (
          <button type="button" className="icon-button" aria-label="Close navigation" onClick={onClose}>
            <X className="icon" aria-hidden="true" />
          </button>
        ) : (
          <Tooltip label={collapsed ? "Expand sidebar" : "Collapse sidebar"} side="right">
            <button
              type="button"
              className="icon-button"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={onToggleCollapse}
            >
              <PanelLeft className="icon" aria-hidden="true" />
            </button>
          </Tooltip>
        )}
      </div>

      <nav aria-label="Primary" className="sidenav-section" data-tour="nav">
        <ul>
          {NAV.map((item) => (
            <NavItem key={item.to} {...item} collapsed={collapsed} onNavigate={onClose} />
          ))}
        </ul>
      </nav>

      <CurrentTicket onNavigate={onClose} />
      <div className="sidenav-spacer" />
      <Account collapsed={collapsed} />
    </>
  );
}
