import { useQuery } from "@tanstack/react-query";
import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { Button, ButtonLink, ErrorPanel, Pipeline, TicketStatusText, TitleBlock } from "../components/ui";
import { api } from "../lib/api";
import { useMe } from "../lib/auth";
import { COMPLETION_GATE } from "../lib/capabilities";
import { currentTicket, difficultyLabel, estimateLabel, nextAction, useTickets } from "../lib/tickets";
import { findSessionForTicket } from "../lib/workplace";
import type { SessionSummary } from "../types/api";
import type { Ticket } from "../types/tickets";
import { PageHead } from "./PageHead";


function CurrentWork({ ticket, session }: { ticket: Ticket; session: SessionSummary | null }) {
  const action = nextAction(ticket);
  const target = session && session.task_count > 0 ? `/sessions/${session.id}` : action.to;
  const label = session && session.task_count > 0 ? "Resume session" : action.label;
  return (
    <section className="panel work" aria-labelledby="work-title">
      <div className="work-head">
        <div className="work-title-wrap">
          <span className="work-meta">
            {ticket.key && <span className="ticket-key mono">{ticket.key}</span>}
            <TicketStatusText status={ticket.status} />
          </span>
          <h2 id="work-title" className="t-title">
            <Link to={target}>{ticket.title}</Link>
          </h2>
        </div>
        <TitleBlock
          className="work-facts"
          cells={[
            { label: "Project", value: ticket.project.repository, mono: true },
            { label: "Difficulty", value: difficultyLabel(ticket.difficulty) },
            { label: "Estimate", value: estimateLabel(ticket.estimated_minutes), mono: true },
          ]}
        />
      </div>
      <div className="work-pipeline">
        <Pipeline current={ticket.status === "completed" ? 5 : null} />
        {ticket.status !== "completed" && (
          <p className="muted t-body-sm">Submit text or PDF in your session workspace to start the 5-stage review.</p>
        )}
      </div>
      <div className="work-next">
        <div>
          <h3 className="work-next-label">Next</h3>
          <p>{action.detail}</p>
        </div>
        <ButtonLink variant="primary" to={target}>
          {label}
          <ArrowRight className="icon" aria-hidden="true" />
        </ButtonLink>
      </div>
    </section>
  );
}

function FirstTicket() {
  return (
    <section className="panel first" aria-labelledby="first-title">
      <h2 id="first-title" className="t-title">
        Start your first ticket
      </h2>
      <p className="measure">
        Pick a ticket to view requirements, set up an optional repository, and start a workplace session with the AI team.
      </p>
      <ol className="first-steps">
        <li>Pick a ticket</li>
        <li>Start session & onboarding</li>
        <li>Submit text or PDF for review</li>
      </ol>
      <ButtonLink variant="primary" to="/tickets">
        Browse tickets
        <ArrowRight className="icon" aria-hidden="true" />
      </ButtonLink>
    </section>
  );
}

export function HomePage() {
  const me = useMe();
  const tickets = useTickets();
  const sessions = useQuery({ queryKey: ["sessions"], queryFn: api.listSessions });
  const ticket = currentTicket(tickets.data);
  const activeSession = ticket ? findSessionForTicket(sessions.data, ticket.id) : null;
  const others = (tickets.data ?? []).filter((item) => item.id !== ticket?.id && item.status === "not_started").slice(0, 3);
  const firstName = (me.data?.name ?? "").split(" ")[0];

  return (
    <>
      <PageHead title="My work">{firstName ? `Welcome back, ${firstName}.` : undefined}</PageHead>

      <div className="home-grid">
        <div className="stack">
          {tickets.isPending && (
            <div className="panel skeleton" aria-busy="true" aria-label="Loading your work">
              <span />
              <span />
              <span />
            </div>
          )}
          {tickets.isError && (
            <ErrorPanel title="Could not load your work" action={<Button onClick={() => tickets.refetch()}>Try again</Button>}>
              The server did not answer. Check your connection, then try again.
            </ErrorPanel>
          )}
          {tickets.isSuccess && (ticket ? <CurrentWork ticket={ticket} session={activeSession} /> : <FirstTicket />)}

          {others.length > 0 && (
            <section aria-labelledby="more-title">
              <div className="section-row">
                <h2 id="more-title" className="t-title">
                  {ticket ? "Up next" : "Tickets to start with"}
                </h2>
                <Link to="/tickets" className="t-body-sm">
                  All tickets
                </Link>
              </div>
              <ul className="ticket-list panel">
                {others.map((item) => (
                  <li key={item.id} className="ticket-row">
                    <div className="ticket-main">
                      <Link className="ticket-title" to={`/tickets/${item.id}`}>
                        {item.title}
                      </Link>
                      <span className="ticket-sub mono">
                        {item.key ? `${item.key} · ` : ""}
                        {item.project.name}
                      </span>
                    </div>
                    <div className="ticket-cols">
                      <span>{difficultyLabel(item.difficulty)}</span>
                      <span className="mono">{estimateLabel(item.estimated_minutes)}</span>
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <aside className="panel ask" aria-labelledby="ask-title">
          <h2 id="ask-title" className="t-title">
            When a ticket is done
          </h2>
          <p className="t-body-sm muted">All three have to be true.</p>
          <ol className="gate-list ask-gate">
            {COMPLETION_GATE.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ol>
          <p className="t-body-sm muted">
            Stuck before then? Ask from your ticket. You get a hint, not the answer.
          </p>
        </aside>
      </div>
    </>
  );
}
