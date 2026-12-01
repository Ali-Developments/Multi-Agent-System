import { useQuery } from "@tanstack/react-query";
import { api } from "./api";
import type { Ticket, TicketStatus } from "../types/tickets";

export function useTickets() {
  return useQuery({ queryKey: ["tickets"], queryFn: api.listTickets });
}

export const STATUS_LABEL: Record<TicketStatus, string> = {
  not_started: "Not started",
  setting_up: "Setting up",
  setup_failed: "Setup failed",
  ready: "Ready to start",
  in_progress: "In progress",
  completed: "Completed",
};

const ACTIVE_ORDER: TicketStatus[] = ["in_progress", "ready", "setting_up", "setup_failed"];

/** The ticket the learner is working on: furthest along first. */
export function currentTicket(tickets: Ticket[] | undefined): Ticket | null {
  if (!tickets) return null;
  for (const status of ACTIVE_ORDER) {
    const found = tickets.find((ticket) => ticket.status === status);
    if (found) return found;
  }
  return null;
}

/** The one thing to do next on a ticket, and where it happens. */
export function nextAction(ticket: Ticket): { label: string; detail: string; to: string } {
  const setup = `/tickets/${ticket.id}/setup`;
  switch (ticket.status) {
    case "setup_failed":
      return { label: "Retry setup", detail: "Your repository could not be created.", to: setup };
    case "setting_up":
      return { label: "Finish setup", detail: "Your repository is being prepared.", to: setup };
    case "ready":
      return { label: "Open your workspace", detail: "Clone your repository and start working.", to: setup };
    case "in_progress":
      return { label: "Open your workspace", detail: "Keep going, then open a pull request.", to: setup };
    case "completed":
      return { label: "View ticket", detail: "Merged and done.", to: setup };
    default:
      return { label: "Set up this ticket", detail: "Get your own copy of the project.", to: setup };
  }
}

export function difficultyLabel(value: string | null): string {
  return value ? value.charAt(0).toUpperCase() + value.slice(1) : "Not rated";
}

export function estimateLabel(minutes: number | null): string {
  if (!minutes) return "No estimate";
  return minutes < 60 ? `${minutes} min` : `${Math.round((minutes / 60) * 10) / 10} h`;
}
