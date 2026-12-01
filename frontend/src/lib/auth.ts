import { useQuery } from "@tanstack/react-query";
import { api, ApiError, getStoredToken } from "./api";

/** The signed-in learner. Disabled (and `isError` false) when there is no token at all. */
export function useMe() {
  const token = getStoredToken();
  return useQuery({
    queryKey: ["me", token],
    queryFn: () => api.getMe(),
    enabled: Boolean(token),
    retry: false,
    staleTime: 60_000,
  });
}

export function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}
