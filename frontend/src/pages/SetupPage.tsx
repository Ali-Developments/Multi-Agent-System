import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CircleAlert, ExternalLink, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { Button, ButtonLink, CopyBlock, ErrorPanel, TicketStatusText, TitleBlock } from "../components/ui";
import { api, ApiError } from "../lib/api";
import type { TicketSetup } from "../types/tickets";
import { SignInButton, useSignInStatus } from "../components/SignInButton";
import { TicketType } from "../components/ui/TicketType";
import { PageHead } from "./PageHead";
import { difficultyLabel, estimateLabel } from "../lib/tickets";

type StepState = "done" | "current" | "pending";

function Step({
  number,
  title,
  state,
  children,
}: {
  number: number;
  title: string;
  state: StepState;
  children?: ReactNode;
}) {
  return (
    <li className="step" data-state={state} aria-current={state === "current" ? "step" : undefined}>
      <span className="step-marker" aria-hidden="true">
        {state === "done" ? <Check className="icon" strokeWidth={2.5} /> : number}
      </span>
      <div className="step-body">
        <h3 className="step-title">
          {title}
          <span className="sr-only">
            {state === "done" ? " (done)" : state === "current" ? " (current step)" : " (not yet)"}
          </span>
        </h3>
        {children && <div className="step-content">{children}</div>}
      </div>
    </li>
  );
}

function LinkGitHub() {
  const status = useSignInStatus();
  if (status.data && !status.data.sign_in_available) {
    return <p className="muted">GitHub sign-in is not set up on this server yet. Ask the team to add the GitHub App.</p>;
  }
  return <SignInButton label="Link your GitHub account" />;
}

function Problem({ children }: { children: ReactNode }) {
  return (
    <p className="field-error" role="alert">
      <CircleAlert className="icon" aria-hidden="true" size={14} />
      {children}
    </p>
  );
}

function SetupSteps({ setup, ticketId }: { setup: TicketSetup; ticketId: string }) {
  const queryClient = useQueryClient();
  const refresh = (data: TicketSetup) => {
    queryClient.setQueryData(["setup", ticketId], data);
    queryClient.invalidateQueries({ queryKey: ["tickets"] });
  };
  const create = useMutation({ mutationFn: () => api.startTicketSetup(ticketId), onSuccess: refresh });
  const check = useMutation({ mutationFn: () => api.getTicketSetup(ticketId), onSuccess: refresh });

  const { github, repository, repository_creation: creation, collaborator } = setup;
  const repoReady = repository?.status === "ready";
  const access = repoReady && collaborator === "accepted";

  const createError =
    create.error instanceof Error ? create.error.message : repository?.status === "failed" ? repository.error : null;

  const repoState: StepState = repoReady ? "done" : github.linked ? "current" : "pending";
  const accessState: StepState = access ? "done" : repoReady ? "current" : "pending";

  return (
    <ol className="steps" aria-label="Setup steps">
      <Step number={1} title="Link your GitHub account" state={github.linked ? "done" : "current"}>
        {github.linked ? (
          <p>
            Signed in as <span className="mono">@{github.login}</span>.
          </p>
        ) : (
          <>
            <p>Sign in with GitHub so we can create a repository for you and invite you to it.</p>
            <LinkGitHub />
          </>
        )}
      </Step>

      <Step number={2} title="Create your repository" state={repoState}>
        {repoReady && repository ? (
          <p>
            Created <span className="mono">{repository.full_name}</span>, a private copy of the project with this
            ticket's starting code.
          </p>
        ) : github.linked ? (
          creation === "no_template" ? (
            <>
              <p>
                This ticket has no GitHub template configured yet. You can continue in the ticket workspace using direct text or PDF submissions.
              </p>
              <div className="action-row">
                <ButtonLink variant="primary" to={`/tickets/${ticketId}`}>
                  Open ticket workspace
                </ButtonLink>
                <ButtonLink to="/tickets">Back to tickets</ButtonLink>
              </div>
            </>
          ) : creation === "not_configured" ? (
            <>
              <p>Repository setup isn't switched on for this server yet. You can still complete this ticket in the workspace via text or PDF.</p>
              <ButtonLink variant="primary" to={`/tickets/${ticketId}`}>
                Open ticket workspace
              </ButtonLink>
            </>
          ) : (
            <>
              <p>
                We make a private copy of the project for you. Only you and the DevSim AI team can see it, and nothing
                you push reaches the original project.
              </p>
              {createError && <Problem>{createError} Try again.</Problem>}
              <Button variant="primary" onClick={() => create.mutate()} disabled={create.isPending}>
                {create.isPending
                  ? "Creating your repository…"
                  : repository?.status === "failed"
                    ? "Try again"
                    : "Create my repository"}
              </Button>
            </>
          )
        ) : null}
      </Step>

      <Step number={3} title="Confirm your access" state={accessState}>
        {access && <p>You're in. You can push to your repository.</p>}
        {repoReady && !access && repository && (
          <>
            <p>
              {collaborator === "pending"
                ? "GitHub sent you an invite to your repository. Accept it, then come back and check again."
                : "We couldn't check your access just now. If you haven't accepted the GitHub invite yet, do that, then check again."}
            </p>
            <div className="action-row">
              {repository.invitation_url && (
                <ButtonLink
                  variant="primary"
                  href={repository.invitation_url}
                  target="_blank"
                  rel="noreferrer"
                  icon={<ExternalLink className="icon" aria-hidden="true" />}
                >
                  Accept on GitHub
                </ButtonLink>
              )}
              <Button
                onClick={() => check.mutate()}
                disabled={check.isPending}
                icon={<RefreshCw className="icon" aria-hidden="true" />}
              >
                {check.isPending ? "Checking…" : "Check again"}
              </Button>
            </div>
            {check.isError && <Problem>Could not reach the server. Try again.</Problem>}
          </>
        )}
      </Step>

      <Step number={4} title="Open your workspace" state={access ? "current" : "pending"}>
        {access && repository?.clone_url && (
          <>
            <p>Clone it, make a branch and start working. Push when you're ready for review.</p>
            <CopyBlock label="Clone command" text={`git clone ${repository.clone_url}`} />
            <div className="action-row">
              {repository.codespaces_url && (
                <ButtonLink
                  variant="primary"
                  href={repository.codespaces_url}
                  target="_blank"
                  rel="noreferrer"
                  icon={<ExternalLink className="icon" aria-hidden="true" />}
                >
                  Open in Codespaces
                </ButtonLink>
              )}
              <ButtonLink to={`/tickets/${ticketId}`}>Open ticket workspace</ButtonLink>
            </div>
          </>
        )}
      </Step>
    </ol>
  );
}

export function SetupPage() {
  const { ticketId = "" } = useParams();
  const setup = useQuery({
    queryKey: ["setup", ticketId],
    queryFn: () => api.getTicketSetup(ticketId),
    retry: false,
  });

  const notFound = setup.error instanceof ApiError && setup.error.status === 404;
  const ticket = setup.data?.ticket;

  return (
    <>
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <ol>
          <li>
            <Link to="/tickets">Tickets</Link>
          </li>
          {ticket?.key && (
            <li aria-current="page">
              <span className="mono">{ticket.key}</span>
            </li>
          )}
        </ol>
      </nav>
      <PageHead title={ticket ? ticket.title : "Set up your repository"}>
        {ticket ? "Get your own copy of the project, then work on it in your editor." : undefined}
      </PageHead>

      {setup.isPending && (
        <div className="panel skeleton" aria-busy="true" aria-label="Loading setup">
          <span />
          <span />
          <span />
        </div>
      )}
      {notFound && (
        <ErrorPanel title="Ticket not found" action={<ButtonLink to="/tickets">Back to tickets</ButtonLink>}>
          This ticket does not exist or is not available yet.
        </ErrorPanel>
      )}
      {setup.isError && !notFound && (
        <ErrorPanel title="Could not load setup" action={<Button onClick={() => setup.refetch()}>Try again</Button>}>
          The server did not answer. Check your connection, then try again.
        </ErrorPanel>
      )}
      {setup.data && ticket && (
        <div className="split">
          <section className="panel" aria-labelledby="setup-heading">
            <h2 id="setup-heading" className="t-title panel-title">
              Set up your repository
            </h2>
            <SetupSteps setup={setup.data} ticketId={ticketId} />
          </section>
          <aside className="stack-sm" aria-label="Ticket details">
            <h2 className="sr-only">Details</h2>
            <TitleBlock
              cells={[
                { label: "Status", value: <TicketStatusText status={ticket.status} />, wide: true },
                { label: "Type", value: <TicketType category={ticket.category} />, wide: !ticket.key },
                ...(ticket.key ? [{ label: "Key", value: ticket.key, mono: true }] : []),
                {
                  label: "Assignee",
                  value: ticket.status === "not_started" ? "Unassigned" : setup.data.github.login ? `@${setup.data.github.login}` : "You",
                  mono: ticket.status !== "not_started" && Boolean(setup.data.github.login),
                },
                { label: "Project", value: ticket.project.repository, mono: true, wide: true },
                { label: "Difficulty", value: difficultyLabel(ticket.difficulty) },
                { label: "Estimate", value: estimateLabel(ticket.estimated_minutes), mono: true },
                ...(ticket.skills.length ? [{ label: "Skills", value: ticket.skills.join(", "), wide: true }] : []),
              ]}
            />
            {ticket.business_context && (
              <section className="panel context" aria-labelledby="context-title">
                <h3 id="context-title" className="context-title">
                  Why it matters
                </h3>
                <p>{ticket.business_context}</p>
              </section>
            )}
          </aside>
        </div>
      )}
    </>
  );
}
