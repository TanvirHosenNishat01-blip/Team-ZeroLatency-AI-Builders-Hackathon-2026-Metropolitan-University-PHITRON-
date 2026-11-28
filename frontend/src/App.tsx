import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Shell } from "./components/Shell";
import { ViewProvider } from "./lib/view";
import { Investigator } from "./pages/Investigator";
import { Latency } from "./pages/Latency";
import { Login } from "./pages/Login";
import { Monitor } from "./pages/Monitor";
import { Overview } from "./pages/Overview";

const Explain = lazy(() => import("./pages/Explain").then((module) => ({ default: module.Explain })));
const Drift = lazy(() => import("./pages/Drift").then((module) => ({ default: module.Drift })));
const Performance = lazy(() => import("./pages/Performance").then((module) => ({ default: module.Performance })));
const Simulation = lazy(() => import("./pages/Simulation").then((module) => ({ default: module.Simulation })));
const Governance = lazy(() => import("./pages/Governance").then((module) => ({ default: module.Governance })));
const Research = lazy(() => import("./pages/Research").then((module) => ({ default: module.Research })));

export function PageFallback() {
  return <p role="status" className="text-sm text-slate-600">Loading page…</p>;
}

export function App() {
  return (
    <ViewProvider>
    <Suspense fallback={<PageFallback />}>
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Shell />}>
        <Route path="/" element={<Overview />} />
        <Route path="/monitor" element={<Monitor />} />
        <Route path="/investigations" element={<Investigator />} />
        <Route path="/explain" element={<Explain />} />
        <Route path="/drift" element={<Drift />} />
        <Route path="/performance" element={<Performance />} />
        <Route path="/latency" element={<Latency />} />
        <Route path="/simulation" element={<Simulation />} />
        <Route path="/governance" element={<Governance />} />
        <Route path="/research" element={<Research />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </Suspense>
    </ViewProvider>
  );
}
