import { useQuery } from "@tanstack/react-query";
import { Github } from "lucide-react";
import { api, GITHUB_SIGN_IN_URL } from "../lib/api";
import { ButtonLink } from "./ui";

export function useSignInStatus() {
  return useQuery({ queryKey: ["github-sign-in-status"], queryFn: api.githubSignInStatus, retry: false });
}

/**
 * Goes straight to GitHub when sign-in is configured; otherwise to /sign-in, which explains why it is not.
 */
export function SignInButton({ variant = "primary", label = "Continue with GitHub" }: { variant?: "primary" | "secondary"; label?: string }) {
  const status = useSignInStatus();
  const icon = <Github className="icon" aria-hidden="true" />;
  if (status.data?.sign_in_available) {
    return (
      <ButtonLink variant={variant} href={GITHUB_SIGN_IN_URL} icon={icon}>
        {label}
      </ButtonLink>
    );
  }
  return (
    <ButtonLink variant={variant} to="/sign-in" icon={icon}>
      {label}
    </ButtonLink>
  );
}
