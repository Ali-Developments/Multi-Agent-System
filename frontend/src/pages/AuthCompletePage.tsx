import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Wordmark } from "../components/shell/Wordmark";
import { ButtonLink, ErrorPanel } from "../components/ui";
import { api, setStoredToken } from "../lib/api";
import { hasOnboarded } from "../lib/onboarding";

/** Landing point after GitHub: reads the token from the URL fragment, removes it from the address bar, signs in. */
export function AuthCompletePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const started = useRef(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (started.current) return; // StrictMode runs effects twice; the fragment is only read once
    started.current = true;
    const token = new URLSearchParams(window.location.hash.slice(1)).get("token");
    window.history.replaceState(null, "", window.location.pathname);
    if (!token) {
      setFailed(true);
      return;
    }
    api
      .getMe(token)
      .then((user) => {
        setStoredToken(token);
        queryClient.clear();
        navigate(hasOnboarded(user.id) ? "/home" : "/welcome", { replace: true });
      })
      .catch(() => setFailed(true));
  }, [navigate, queryClient]);

  return (
    <main className="signin signin-main-only">
      <Wordmark />
      {failed ? (
        <ErrorPanel
          title="Sign-in did not finish"
          action={<ButtonLink to="/sign-in">Back to sign-in</ButtonLink>}
        >
          The sign-in link was missing or already used. Start again from the sign-in page.
        </ErrorPanel>
      ) : (
        <p className="muted" role="status">
          Finishing sign-in…
        </p>
      )}
    </main>
  );
}
