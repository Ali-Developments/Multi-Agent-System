import { useSignInStatus } from "../components/SignInButton";
import { SetupPage } from "./SetupPage";
import { WorkspacePage } from "./WorkspacePage";

/** With a GitHub App configured a ticket uses the repository setup; without one it is done in the app. */
export function TicketPage() {
  const status = useSignInStatus();
  if (status.isPending) return <p className="muted">Loading…</p>;
  return status.data?.sign_in_available ? <SetupPage /> : <WorkspacePage />;
}
