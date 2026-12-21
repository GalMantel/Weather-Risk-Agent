import { Loader2 } from "lucide-react";
import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { RequireAdmin, RequireAuth } from "./auth/guards";
import { AppShell } from "./layout/AppShell";
import { ChatPage } from "./pages/ChatPage";
import { LoginPage } from "./pages/LoginPage";

// Charts + map topology are heavy: load them only when a page needs them.
const RiskMapPage = lazy(() => import("./pages/RiskMapPage").then((m) => ({ default: m.RiskMapPage })));
const DashboardPage = lazy(() => import("./pages/admin/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const FinOpsPage = lazy(() => import("./pages/admin/FinOpsPage").then((m) => ({ default: m.FinOpsPage })));
const EvalsPage = lazy(() => import("./pages/admin/EvalsPage").then((m) => ({ default: m.EvalsPage })));

function Page({ children }: { children: ReactNode }) {
  return (
    <Suspense fallback={<div className="h-64 grid place-items-center text-muted"><Loader2 className="size-5 animate-spin" /></div>}>
      {children}
    </Suspense>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth><AppShell /></RequireAuth>}>
        <Route index element={<ChatPage />} />
        <Route path="map" element={<Page><RiskMapPage /></Page>} />
        <Route path="hubs" element={<Navigate to="/map" replace />} />
        <Route path="admin" element={<RequireAdmin><Navigate to="/admin/dashboard" replace /></RequireAdmin>} />
        <Route path="admin/dashboard" element={<RequireAdmin><Page><DashboardPage /></Page></RequireAdmin>} />
        <Route path="admin/finops" element={<RequireAdmin><Page><FinOpsPage /></Page></RequireAdmin>} />
        <Route path="admin/evals" element={<RequireAdmin><Page><EvalsPage /></Page></RequireAdmin>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
