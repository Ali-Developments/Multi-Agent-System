import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { getStoredToken, setStoredToken, subscribeUnauthorized } from "../../lib/api";
import { isUnauthorized, useMe } from "../../lib/auth";
import { Button, ErrorPanel } from "../ui";

/** Everything inside needs a signed-in learner. No token, or a rejected one, goes to /sign-in. */
export function RequireAuth() {
  const location = useLocation();
  const queryClient = useQueryClient();
  const me = useMe();
  const [expired, setExpired] = useState(false);
  const rejected = expired || (me.isError && isUnauthorized(me.error));

  useEffect(() => {
    return subscribeUnauthorized(() => {
      queryClient.clear();
      setExpired(true);
    });
  }, [queryClient]);

  useEffect(() => {
    if (rejected) setStoredToken("");
  }, [rejected]);

  if (!getStoredToken() || rejected) {
    return <Navigate to="/sign-in" replace state={{ from: location.pathname }} />;
  }
  if (me.isError) {
    return (
      <div className="page">
        <ErrorPanel
          title="Can't reach DevSim AI"
          action={<Button onClick={() => me.refetch()}>Try again</Button>}
        >
          The server did not answer. Check that it is running, then try again.
        </ErrorPanel>
      </div>
    );
  }
  if (me.isPending) {
    return (
      <div className="page" role="status">
        <p className="muted">Opening your workspace…</p>
      </div>
    );
  }
  return <Outlet />;
}
