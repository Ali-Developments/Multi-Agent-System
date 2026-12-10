import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-sans/latin-700.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
// Arabic faces are declared with unicode-range, so the files download only when Arabic text is on the page.
import "@fontsource/ibm-plex-sans-arabic/arabic-400.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-600.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/shell/AppShell";
import { RequireAuth } from "./components/shell/RequireAuth";
import { AuthCompletePage } from "./pages/AuthCompletePage";
import { DesignPage } from "./pages/DesignPage";
import { HomePage } from "./pages/HomePage";
import { LandingPage } from "./pages/LandingPage";
import { NotFoundPage, PerformancePage, ProfilePage } from "./pages/Placeholders";
import { SetupPage } from "./pages/SetupPage";
import { SessionWorkspacePage } from "./pages/SessionWorkspacePage";
import { SignInPage } from "./pages/SignInPage";
import { TicketsPage } from "./pages/TicketsPage";
import { TicketWorkspacePage } from "./pages/TicketWorkspacePage";
import { WelcomePage } from "./pages/WelcomePage";
import "./index.css";

const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: 10_000, retry: 1 } } });

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/sign-in" element={<SignInPage />} />
          <Route path="/auth/complete" element={<AuthCompletePage />} />
          <Route element={<RequireAuth />}>
            <Route path="/welcome" element={<WelcomePage />} />
            <Route element={<AppShell />}>
              <Route path="/home" element={<HomePage />} />
              <Route path="/tickets" element={<TicketsPage />} />
              <Route path="/tickets/:ticketId" element={<TicketWorkspacePage />} />
              <Route path="/tickets/:ticketId/setup" element={<SetupPage />} />
              <Route path="/sessions/:sessionId" element={<SessionWorkspacePage />} />
              <Route path="/team" element={<Navigate to="/home" replace />} />
              <Route path="/performance" element={<PerformancePage />} />
              <Route path="/my-work" element={<Navigate to="/home" replace />} />
              <Route path="/profile" element={<ProfilePage />} />
              <Route path="/design" element={<DesignPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
