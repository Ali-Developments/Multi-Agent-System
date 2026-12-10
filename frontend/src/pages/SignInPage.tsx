import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Github } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { useSignInStatus } from "../components/SignInButton";
import { Wordmark } from "../components/shell/Wordmark";
import { Button, ButtonLink, ErrorPanel, InputField } from "../components/ui";
import { api, getStoredToken, GITHUB_SIGN_IN_URL, setStoredToken } from "../lib/api";
import { hasOnboarded } from "../lib/onboarding";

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
  "Work real engineering tickets and submit solutions directly in text or PDF.",
  "Ask the AI team for requirements clarifications, progressive hints, and evidence-backed reviews.",
  "When GitHub App sign-in is enabled, you can also link a private copy of the repository.",
];

export function SignInPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const status = useSignInStatus();
  const [name, setName] = useState("");
  const [githubLogin, setGithubLogin] = useState("");
  const [tokenInput, setTokenInput] = useState("");
  const [mode, setMode] = useState<"register" | "token">("register");
  const [nameError, setNameError] = useState("");
  const [tokenError, setTokenError] = useState("");

  const register = useMutation({
    mutationFn: () =>
      api.registerUser({
        name: name.trim(),
        github_login: githubLogin.trim() || null,
      }),
    onSuccess: (user) => {
      setStoredToken(user.token);
      queryClient.clear();
      navigate(hasOnboarded(user.id) ? "/home" : "/welcome", { replace: true });
    },
  });

  const signInWithToken = useMutation({
    mutationFn: async () => {
      const cleaned = tokenInput.trim();
      const user = await api.getMe(cleaned);
      return { user, token: cleaned };
    },
    onSuccess: ({ user, token }) => {
      setStoredToken(token);
      queryClient.clear();
      navigate(hasOnboarded(user.id) ? "/home" : "/welcome", { replace: true });
    },
  });

  if (getStoredToken() && !register.isSuccess && !signInWithToken.isSuccess) {
    return <Navigate to="/home" replace />;
  }

  const failure = SIGN_IN_ERRORS[params.get("error") ?? ""];
  const unavailable = status.data && !status.data.sign_in_available;

  function onRegisterSubmit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setNameError("Enter your name to create a workspace account.");
      return;
    }
    setNameError("");
    register.mutate();
  }

  function onTokenSubmit(event: FormEvent) {
    event.preventDefault();
    if (!tokenInput.trim()) {
      setTokenError("Paste a valid bearer token.");
      return;
    }
    setTokenError("");
    signInWithToken.mutate();
  }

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
          <p>Sign in with GitHub when configured, or create a direct workspace account to start right away.</p>

          {failure && <ErrorPanel title={failure.title}>{failure.body}</ErrorPanel>}
          {status.isError && (
            <ErrorPanel title="Can't reach DevSim AI">
              The server did not answer. Check that the backend is running, then reload this page.
            </ErrorPanel>
          )}
          {unavailable && (
            <ErrorPanel title="GitHub sign-in is not configured">
              Use workspace registration or an existing token below to enter the simulator.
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

          <div className="signin-divider">
            <span className="t-label muted">Workspace account</span>
            <div className="segmented" role="group" aria-label="Workspace sign-in method">
              <button type="button" aria-pressed={mode === "register"} onClick={() => setMode("register")}>
                New account
              </button>
              <button type="button" aria-pressed={mode === "token"} onClick={() => setMode("token")}>
                Bearer token
              </button>
            </div>
          </div>

          {mode === "register" ? (
            <form className="stack-sm" onSubmit={onRegisterSubmit} noValidate>
              <InputField
                label="Full name"
                placeholder="e.g. Omar Hassan"
                value={name}
                onChange={(e) => setName(e.target.value)}
                error={nameError}
                required
              />
              <InputField
                label="GitHub username (optional)"
                placeholder="octocat"
                value={githubLogin}
                onChange={(e) => setGithubLogin(e.target.value)}
              />
              {register.isError && (
                <ErrorPanel title="Could not create account">
                  {register.error instanceof Error ? register.error.message : "Try again in a moment."}
                </ErrorPanel>
              )}
              <Button
                type="submit"
                variant={status.data?.sign_in_available ? "secondary" : "primary"}
                className="btn-block"
                disabled={register.isPending}
              >
                {register.isPending ? "Creating account…" : "Create workspace account"}
                <ArrowRight className="icon" aria-hidden="true" />
              </Button>
            </form>
          ) : (
            <form className="stack-sm" onSubmit={onTokenSubmit} noValidate>
              <InputField
                label="Bearer token"
                type="password"
                placeholder="Paste your application token"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                error={tokenError}
                required
              />
              {signInWithToken.isError && (
                <ErrorPanel title="Token rejected">
                  {signInWithToken.error instanceof Error
                    ? signInWithToken.error.message
                    : "Check your bearer token and try again."}
                </ErrorPanel>
              )}
              <Button
                type="submit"
                variant={status.data?.sign_in_available ? "secondary" : "primary"}
                className="btn-block"
                disabled={signInWithToken.isPending}
              >
                {signInWithToken.isPending ? "Verifying token…" : "Sign in with token"}
              </Button>
            </form>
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
