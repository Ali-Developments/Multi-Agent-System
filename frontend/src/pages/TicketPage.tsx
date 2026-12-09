import { Splash } from "../components/ui/Splash";
import { useSignInStatus } from "../components/SignInButton";
import { SetupPage } from "./SetupPage";
import { WorkspacePage } from "./WorkspacePage";

/** With a GitHub App configured a ticket uses the repository setup; without one it is done in the app. */
export function TicketPage() {
  const status = useSignInStatus();
  if (status.isPending) return <Splash label="Loading" />;
  return status.data?.sign_in_available ? <SetupPage /> : <WorkspacePage />;
}
