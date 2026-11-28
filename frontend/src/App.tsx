import { Navigate, Route, Routes } from "react-router-dom";
import { Shell } from "./components/Shell";
import { Drift } from "./pages/Drift";
import { Explain } from "./pages/Explain";
import { Governance } from "./pages/Governance";
import { Investigator } from "./pages/Investigator";
import { Latency } from "./pages/Latency";
import { Login } from "./pages/Login";
import { Monitor } from "./pages/Monitor";
import { Overview } from "./pages/Overview";
import { Performance } from "./pages/Performance";
import { Research } from "./pages/Research";
import { Simulation } from "./pages/Simulation";

export function App() {
  return (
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
  );
}
