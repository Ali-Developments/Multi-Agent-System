import { ArrowLeft, ArrowRight, Sparkles, Ticket, Workflow } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Wordmark } from "../components/shell/Wordmark";
import { Button, ButtonLink, Pipeline, TicketStatusText } from "../components/ui";
import { useMe } from "../lib/auth";
import { markOnboarded } from "../lib/onboarding";
import { difficultyLabel, estimateLabel, useTickets } from "../lib/tickets";
import { AiScope } from "../components/AiScope";
import { COMPLETION_GATE } from "../lib/capabilities";


function FirstTickets({ onPick }: { onPick: () => void }) {
  const tickets = useTickets();
  if (tickets.isPending) return <p className="muted" role="status">Loading tickets…</p>;
  if (tickets.isError) return <p className="muted">Tickets could not be loaded. You can pick one later from Tickets.</p>;
  const items = (tickets.data ?? []).slice(0, 3);
  if (items.length === 0) {
    return <p className="muted">No tickets are available yet. They appear once the team validates a scenario.</p>;
  }
  return (
    <ul className="choice-list">
      {items.map((ticket) => (
        <li key={ticket.id}>
          <Link className="choice" to={`/tickets/${ticket.id}/setup`} onClick={onPick}>
            <span className="choice-title">{ticket.title}</span>
            <span className="choice-meta">
              <span className="mono">{ticket.project.name}</span>
              <span>{difficultyLabel(ticket.difficulty)}</span>
              <span className="mono">{estimateLabel(ticket.estimated_minutes)}</span>
              <TicketStatusText status={ticket.status} />
            </span>
            <ArrowRight className="icon choice-arrow" aria-hidden="true" />
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** First run after sign-in: what the AI does, the review loop, then a real first ticket. Skippable at every step. */
export function WelcomePage() {
  const me = useMe();
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const firstName = (me.data?.name ?? "").split(" ")[0];

  const finish = (to: string) => {
    if (me.data) markOnboarded(me.data.id);
    navigate(to);
  };

  const steps = [
    {
      Icon: Sparkles,
      title: firstName ? `Welcome, ${firstName}. Here is how it works.` : "Here is how it works.",
      body: "You write the code. The AI answers your questions, gives hints when you are stuck and reviews your work.",
      content: <AiScope />,
    },
    {
      Icon: Workflow,
      title: "How a ticket gets finished.",
      body: "After you ask for review, your pull request goes through five steps. Code review starts once the tests pass.",
      content: (
        <div className="stack-sm">
          <Pipeline current={null} />
          <div className="gate">
            <h3 className="gate-title">A ticket is done when all three are true</h3>
            <ol className="gate-list">
              {COMPLETION_GATE.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ol>
          </div>
        </div>
      ),
    },
    {
      Icon: Ticket,
      title: "Pick your first ticket.",
      body: "Choose one to start. We make you a private copy of the project to work in.",
      content: <FirstTickets onPick={() => me.data && markOnboarded(me.data.id)} />,
    },
  ];
  const current = steps[step];

  return (
    <div className="welcome">
      <header className="welcome-bar">
        <Wordmark to="/home" />
        <p className="welcome-progress mono" aria-live="polite">
          Step {step + 1} of {steps.length}
        </p>
        <button type="button" className="text-link" onClick={() => finish("/home")}>
          Skip for now
        </button>
      </header>
      <div className="welcome-track" aria-hidden="true">
        {steps.map((_, index) => (
          <span key={index} data-done={index <= step} />
        ))}
      </div>
      <main className="welcome-main" id="content">
        <div key={step} className="welcome-step">
          <span className="welcome-icon" aria-hidden="true">
            <current.Icon className="icon" />
          </span>
          <h1 className="t-headline">{current.title}</h1>
          <p className="measure welcome-lede">{current.body}</p>
          <div className="welcome-content">{current.content}</div>
        </div>
        <div className="welcome-nav">
          {step > 0 ? (
            <Button onClick={() => setStep(step - 1)} icon={<ArrowLeft className="icon" aria-hidden="true" />}>
              Back
            </Button>
          ) : (
            <span />
          )}
          {step < steps.length - 1 ? (
            <Button variant="primary" onClick={() => setStep(step + 1)}>
              Continue
              <ArrowRight className="icon" aria-hidden="true" />
            </Button>
          ) : (
            <ButtonLink to="/tickets" onClick={() => me.data && markOnboarded(me.data.id)}>
              See all tickets
            </ButtonLink>
          )}
        </div>
      </main>
    </div>
  );
}
