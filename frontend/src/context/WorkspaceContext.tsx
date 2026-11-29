import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  type ReactNode,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  api,
  getStoredSessionId,
  getStoredToken,
  setStoredSessionId,
  setStoredToken,
} from "../lib/api";
import type {
  AgentRole,
  ProjectManifest,
  ScenarioItem,
  SessionDetail,
  SessionSummary,
  UserProfile,
} from "../types/api";

interface WorkspaceContextValue {
  token: string;
  user: UserProfile | null;
  isAuthLoading: boolean;
  authError: string | null;
  loginWithToken: (rawToken: string) => Promise<void>;
  registerDeveloper: (input: {
    name: string;
    github_login?: string;
    experience_level?: string;
    focus_area?: string;
  }) => Promise<string>;
  logout: () => void;
  catalogError: string | null;
  isCatalogLoading: boolean;
  projects: ProjectManifest[];
  scenarios: ScenarioItem[];
  sessions: SessionSummary[];
  activeSessionId: string;
  setActiveSessionId: (id: string) => void;
  activeSession: SessionDetail | null;
  isSessionLoading: boolean;
  activeRole: AgentRole;
  setActiveRole: (role: AgentRole) => void;
  startScenarioSession: (scenarioId: string) => Promise<string>;
  refreshWorkspace: () => Promise<void>;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [token, setTokenState] = useState<string>(() => getStoredToken());
  const [activeSessionId, setActiveSessionIdState] = useState<string>(() =>
    getStoredSessionId()
  );
  const [activeRole, setActiveRole] = useState<AgentRole>("senior");
  const [authError, setAuthError] = useState<string | null>(null);

  const setActiveSessionId = useCallback((id: string) => {
    setActiveSessionIdState(id);
    setStoredSessionId(id);
  }, []);

  const userQuery = useQuery({
    queryKey: ["me", token],
    queryFn: () => api.getMe(token),
    enabled: Boolean(token),
    retry: false,
  });

  const catalogQuery = useQuery({
    queryKey: ["catalog", token],
    queryFn: async () => {
      // Eliminate waterfalls: fetch projects, scenarios, and sessions in parallel
      const [projects, scenarios, sessions] = await Promise.all([
        api.listProjects(),
        api.listScenarios(),
        api.listSessions(),
      ]);
      return { projects, scenarios, sessions };
    },
    enabled: Boolean(token && userQuery.data),
  });

  useEffect(() => {
    const sessions = catalogQuery.data?.sessions;
    if (!sessions || sessions.length === 0) return;
    if (!activeSessionId) {
      setActiveSessionId(sessions[0].id);
    }
  }, [catalogQuery.data?.sessions, activeSessionId, setActiveSessionId]);

  const activeSessionQuery = useQuery({
    queryKey: ["sessionDetail", activeSessionId, token],
    queryFn: () => api.getSessionDetail(activeSessionId),
    enabled: Boolean(token && userQuery.data && activeSessionId),
    refetchInterval: 5000,
  });

  const loginWithToken = useCallback(
    async (rawToken: string) => {
      setAuthError(null);
      const cleaned = rawToken.trim();
      if (!cleaned) {
        setAuthError("Enter a valid application bearer token.");
        throw new Error("Empty token");
      }
      const profile = await api.getMe(cleaned);
      queryClient.clear();
      setActiveSessionId("");
      setStoredToken(cleaned);
      setTokenState(cleaned);
      queryClient.setQueryData(["me", cleaned], profile);
    },
    [queryClient]
  );

  const registerDeveloper = useCallback(
    async (input: {
      name: string;
      github_login?: string;
      experience_level?: string;
      focus_area?: string;
    }) => {
      setAuthError(null);
      const created = await api.registerUser({
        name: input.name,
        github_login: input.github_login || null,
        preferences: {
          experience_level: input.experience_level || "junior",
          focus_area: input.focus_area || "backend_python",
        },
      });
      queryClient.clear();
      setActiveSessionId("");
      setStoredToken(created.token);
      setTokenState(created.token);
      queryClient.setQueryData(["me", created.token], created);

      await queryClient.invalidateQueries({ queryKey: ["catalog"] });
      return created.token;
    },
    [queryClient, setActiveSessionId]
  );

  const logout = useCallback(() => {
    setStoredToken("");
    setStoredSessionId("");
    setTokenState("");
    setActiveSessionIdState("");
    queryClient.clear();
  }, [queryClient]);

  const startScenarioSession = useCallback(
    async (scenarioId: string) => {
      const created = await api.createSession(scenarioId, null);
      setActiveSessionId(created.id);
      await api.onboardSession(created.id);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["catalog"] }),
        queryClient.invalidateQueries({ queryKey: ["sessionDetail", created.id] }),
      ]);
      return created.id;
    },
    [queryClient, setActiveSessionId]
  );

  const refreshWorkspace = useCallback(async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["catalog"] }),
      queryClient.invalidateQueries({ queryKey: ["sessionDetail"] }),
    ]);
  }, [queryClient]);

  return (
    <WorkspaceContext.Provider
      value={{
        token,
        user: userQuery.data || null,
        isAuthLoading: userQuery.isLoading,
        authError:
          authError ||
          (userQuery.error instanceof Error ? userQuery.error.message : null),
        loginWithToken,
        registerDeveloper,
        logout,
        catalogError: catalogQuery.error?.message || activeSessionQuery.error?.message || null,
        isCatalogLoading: catalogQuery.isLoading,
        projects: catalogQuery.data?.projects || [],
        scenarios: catalogQuery.data?.scenarios || [],
        sessions: catalogQuery.data?.sessions || [],
        activeSessionId,
        setActiveSessionId,
        activeSession: activeSessionQuery.data || null,
        isSessionLoading: activeSessionQuery.isLoading,
        activeRole,
        setActiveRole,
        startScenarioSession,
        refreshWorkspace,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error("useWorkspace must be used within a WorkspaceProvider");
  }
  return ctx;
}

