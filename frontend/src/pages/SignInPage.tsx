import { Github } from "lucide-react";
import { Navigate, useSearchParams } from "react-router-dom";
import { useSignInStatus } from "../components/SignInButton";
import { Wordmark } from "../components/shell/Wordmark";
import { ButtonLink, ErrorPanel } from "../components/ui";
import { getStoredToken, GITHUB_SIGN_IN_URL } from "../lib/api";

const SIGN_IN_ERRORS: Record<string, { title: string; body: string }> = {
  denied: {
    title: "GitHub sign-in was cancelled",
    body: "Nothing was changed. Continue with GitHub when you are ready.",
  },
  state: {
    title: "That sign-in link expired",
    body: "It took too long, or was opened in a different browser. Start again from here.",
  },
  github: {
    title: "GitHub did not accept the sign-in",
    body: "Start again. If it keeps happening, ask the team to check the GitHub App settings.",
  },
  github_unreachable: {
    title: "GitHub did not respond",
    body: "Try again in a minute.",
  },
};

const WHAT_HAPPENS = [
  "GitHub tells us who you are. We do not read or change your own repositories.",
  "For each ticket you start, we create a private repository and invite you to it.",
  "Your work stays in that repository. It never reaches the original project.",
];

export function SignInPage() {
  const [params] = useSearchParams();
  const status = useSignInStatus();

  if (getStoredToken()) return <Navigate to="/home" replace />;

  const failure = SIGN_IN_ERRORS[params.get("error") ?? ""];
  const unavailable = status.data && !status.data.sign_in_available;

  return (
    <div className="signin">
      <header className="signin-bar">
        <Wordmark />
      </header>
      <main className="signin-main" id="content">
        <section className="signin-card panel" aria-labelledby="signin-title">
          <h1 id="signin-title" className="t-headline">
            Sign in to DevSim AI
          </h1>
          <p>Use your GitHub account. Your tickets, repositories and reviews are tied to it.</p>

          {failure && <ErrorPanel title={failure.title}>{failure.body}</ErrorPanel>}
          {status.isError && (
            <ErrorPanel title="Can't reach DevSim AI">
              The server did not answer. Check that the backend is running, then reload this page.
            </ErrorPanel>
          )}
          {unavailable && (
            <ErrorPanel title="GitHub sign-in is not set up">
              This server has no GitHub App settings yet. Ask the team to add them, then reload this page.
            </ErrorPanel>
          )}

          {status.isPending && (
            <p className="muted" role="status">
              Checking sign-in…
            </p>
          )}
          {status.data?.sign_in_available && (
            <ButtonLink
              variant="primary"
              className="btn-block"
              href={GITHUB_SIGN_IN_URL}
              icon={<Github className="icon" aria-hidden="true" />}
            >
              Continue with GitHub
            </ButtonLink>
          )}
        </section>

        <section className="signin-aside" aria-labelledby="happens-title">
          <h2 id="happens-title" className="t-title">
            What happens when you sign in
          </h2>
          <ol className="happens">
            {WHAT_HAPPENS.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ol>
        </section>
      </main>
    </div>
  );
}
