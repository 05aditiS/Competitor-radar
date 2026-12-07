import { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { ApiKeyNotice, AppLayout, Shell } from "./components/Layout";
import { CompetitorDetailPage } from "./pages/CompetitorDetail";
import { CompetitorsPage } from "./pages/Competitors";
import { DashboardPage } from "./pages/Dashboard";
import { FeedPage } from "./pages/Feed";
import { NotFoundPage } from "./pages/NotFound";
import { OnboardingPage } from "./pages/Onboarding";
import { SettingsPage } from "./pages/Settings";

export function App() {
  const [queryClient] = useState(() => new QueryClient({
    defaultOptions: { queries: { staleTime: 20_000, retry: 1 } },
  }));
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <ApiKeyNotice />
        <Routes>
          <Route path="/onboarding" element={<OnboardingPage />} />
          <Route path="/settings" element={<Shell><SettingsPage /></Shell>} />
          <Route element={<AppLayout />}>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/feed" element={<FeedPage />} />
            <Route path="/competitors" element={<CompetitorsPage />} />
            <Route path="/competitors/:id" element={<CompetitorDetailPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
