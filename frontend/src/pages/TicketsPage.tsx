import { LayoutList, SquareKanban } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Button, EmptyPanel, ErrorPanel, SelectField, TicketStatusText } from "../components/ui";
import { TicketType } from "../components/ui/TicketType";
import { difficultyLabel, estimateLabel, useTickets } from "../lib/tickets";
import type { Ticket, TicketStatus } from "../types/tickets";
import { PageHead } from "./PageHead";

type View = "list" | "board";
const VIEW_KEY = "devsim-tickets-view";

const COLUMNS: { title: string; statuses: TicketStatus[] }[] = [
  { title: "To do", statuses: ["not_started"] },
  { title: "In progress", statuses: ["setting_up", "setup_failed", "ready", "in_progress"] },
  { title: "Done", statuses: ["completed"] },
];

function storedView(): View {
  try {
    return localStorage.getItem(VIEW_KEY) === "board" ? "board" : "list";
  } catch {
    return "list";
  }
}

function TicketKey({ ticket }: { ticket: Ticket }) {
  return ticket.key ? <span className="ticket-key mono">{ticket.key}</span> : null;
}

/** Jira-style issue table: type, key, summary, then the facts in fixed columns. */
function ListView({ tickets }: { tickets: Ticket[] }) {
  return (
    <div className="issue-table panel">
      <table>
        <thead>
          <tr>
            <th scope="col" className="col-type">
              <span className="sr-only">Type</span>
            </th>
            <th scope="col" className="col-key">
              Key
            </th>
            <th scope="col">Summary</th>
            <th scope="col" className="col-project">
              Project
            </th>
            <th scope="col" className="col-difficulty">
              Difficulty
            </th>
            <th scope="col" className="col-estimate">
              Estimate
            </th>
            <th scope="col" className="col-status">
              Status
            </th>
          </tr>
        </thead>
        <tbody>
          {tickets.map((ticket) => (
            <tr key={ticket.id}>
              <td className="col-type">
                <TicketType category={ticket.category} iconOnly />
              </td>
              <td className="col-key">
                <TicketKey ticket={ticket} />
              </td>
              <td className="col-summary">
                <Link className="ticket-title" to={`/tickets/${ticket.id}/setup`}>
                  {ticket.title}
                </Link>
                <span className="issue-mobile-meta">
                  <span className="mono">{ticket.project.name}</span>
                  <span>{difficultyLabel(ticket.difficulty)}</span>
                  <span className="mono">{estimateLabel(ticket.estimated_minutes)}</span>
                  <TicketStatusText status={ticket.status} />
                </span>
              </td>
              <td className="col-project mono">{ticket.project.name}</td>
              <td className="col-difficulty">{difficultyLabel(ticket.difficulty)}</td>
              <td className="col-estimate mono">{estimateLabel(ticket.estimated_minutes)}</td>
              <td className="col-status">
                <TicketStatusText status={ticket.status} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Jira-style board: one column per state, one card per ticket. */
function BoardView({ tickets }: { tickets: Ticket[] }) {
  return (
    <div className="board">
      {COLUMNS.map((column) => {
        const items = tickets.filter((ticket) => column.statuses.includes(ticket.status));
        const headingId = `col-${column.title.replace(/\s+/g, "-").toLowerCase()}`;
        return (
          <section key={column.title} className="board-column" aria-labelledby={headingId}>
            <h2 id={headingId} className="board-title">
              {column.title} <span className="mono muted">{items.length}</span>
            </h2>
            {items.length === 0 ? (
              <p className="board-empty muted t-body-sm">No tickets</p>
            ) : (
              <ul className="board-list">
                {items.map((ticket) => (
                  <li key={ticket.id} className="board-card">
                    <Link className="board-card-title" to={`/tickets/${ticket.id}/setup`}>
                      {ticket.title}
                    </Link>
                    <div className="board-card-meta">
                      <TicketType category={ticket.category} iconOnly />
                      <TicketKey ticket={ticket} />
                      <span className="mono muted">{estimateLabel(ticket.estimated_minutes)}</span>
                    </div>
                    {column.title === "In progress" && <TicketStatusText status={ticket.status} />}
                  </li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}

export function TicketsPage() {
  const tickets = useTickets();
  const [project, setProject] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [view, setView] = useState<View>(storedView);

  const items = useMemo(() => tickets.data ?? [], [tickets.data]);
  const projects = useMemo(() => [...new Set(items.map((t) => t.project.name))].sort(), [items]);
  const difficulties = useMemo(
    () => [...new Set(items.map((t) => t.difficulty).filter((d): d is string => Boolean(d)))],
    [items],
  );
  const shown = items.filter((t) => (!project || t.project.name === project) && (!difficulty || t.difficulty === difficulty));

  const chooseView = (next: View) => {
    setView(next);
    try {
      localStorage.setItem(VIEW_KEY, next);
    } catch {
      /* ignore */
    }
  };

  return (
    <>
      <PageHead title="Tickets">
        Real tasks from open-source projects. Each one comes with your own private copy of the project.
      </PageHead>

      {tickets.isPending && (
        <div className="panel skeleton" aria-busy="true" aria-label="Loading tickets">
          <span />
          <span />
          <span />
        </div>
      )}
      {tickets.isError && (
        <ErrorPanel title="Could not load tickets" action={<Button onClick={() => tickets.refetch()}>Try again</Button>}>
          The server did not answer. Check your connection, then try again.
        </ErrorPanel>
      )}
      {tickets.isSuccess && items.length === 0 && (
        <EmptyPanel title="No tickets available yet">
          New tickets show up here as soon as they are ready. Check back soon.
        </EmptyPanel>
      )}
      {tickets.isSuccess && items.length > 0 && (
        <div className="stack">
          <div className="toolbar">
            <SelectField
              label="Project"
              value={project}
              onChange={(event) => setProject(event.target.value)}
              options={[{ value: "", label: "All projects" }, ...projects.map((p) => ({ value: p, label: p }))]}
            />
            <SelectField
              label="Difficulty"
              value={difficulty}
              onChange={(event) => setDifficulty(event.target.value)}
              options={[{ value: "", label: "Any difficulty" }, ...difficulties.map((d) => ({ value: d, label: difficultyLabel(d) }))]}
            />
            <div className="toolbar-end">
              <p className="muted t-body-sm" aria-live="polite">
                {shown.length} of {items.length} {items.length === 1 ? "ticket" : "tickets"}
              </p>
              <div className="segmented" role="group" aria-label="View">
                <button type="button" aria-pressed={view === "list"} onClick={() => chooseView("list")}>
                  <LayoutList className="icon" aria-hidden="true" />
                  List
                </button>
                <button type="button" aria-pressed={view === "board"} onClick={() => chooseView("board")}>
                  <SquareKanban className="icon" aria-hidden="true" />
                  Board
                </button>
              </div>
            </div>
          </div>

          {shown.length === 0 ? (
            <EmptyPanel
              title="No tickets match"
              action={
                <Button
                  onClick={() => {
                    setProject("");
                    setDifficulty("");
                  }}
                >
                  Clear filters
                </Button>
              }
            >
              Nothing fits that project and difficulty together.
            </EmptyPanel>
          ) : view === "list" ? (
            <ListView tickets={shown} />
          ) : (
            <BoardView tickets={shown} />
          )}
        </div>
      )}
    </>
  );
}
