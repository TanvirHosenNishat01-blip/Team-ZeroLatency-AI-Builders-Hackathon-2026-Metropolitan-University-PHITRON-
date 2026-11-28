import { NavLink, Navigate, Outlet } from "react-router-dom";
import { useState } from "react";
import { useAuth } from "../lib/auth";

const NAV = [
  { to: "/", label: "Overview", roles: ["payment_ops", "fraud_analyst", "ml_engineer"] },
  { to: "/monitor", label: "Live monitor", roles: ["payment_ops", "fraud_analyst", "ml_engineer"] },
  { to: "/investigations", label: "Investigations", roles: ["payment_ops", "fraud_analyst", "ml_engineer"] },
  { to: "/explain", label: "Explanations", roles: ["fraud_analyst", "ml_engineer"] },
  { to: "/drift", label: "Drift sentinel", roles: ["ml_engineer"] },
  { to: "/performance", label: "Performance", roles: ["ml_engineer"] },
  { to: "/latency", label: "Latency", roles: ["payment_ops", "fraud_analyst", "ml_engineer"] },
  { to: "/simulation", label: "Simulation lab", roles: ["payment_ops", "ml_engineer"] },
  { to: "/governance", label: "Governance", roles: ["ml_engineer"] },
  { to: "/research", label: "Research", roles: ["payment_ops", "fraud_analyst", "ml_engineer"] },
];

export function Shell() {
  const { session, logout } = useAuth();
  const [open, setOpen] = useState(false);
  if (!session) return <Navigate to="/login" replace />;
  const items = NAV.filter((item) => item.roles.includes(session.role));
  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_1fr]">
      <aside className={`${open ? "block" : "hidden"} border-b border-white/10 bg-navy text-white md:block`}>
        <div className="px-5 py-5">
          <p className="font-serif text-2xl leading-none">FraudPulse</p>
          <p className="mt-1 text-xs uppercase tracking-[0.16em] text-teal-200">LatencyZero · demo</p>
        </div>
        <nav className="flex flex-col px-3 pb-6" aria-label="Primary">
          {items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `rounded-md px-3 py-2 text-sm ${isActive ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"}`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0">
        <header className="flex items-center justify-between border-b border-line bg-white px-4 py-3 md:px-6">
          <button className="rounded-md border border-line px-2 py-1 text-sm md:hidden" type="button" onClick={() => setOpen((value) => !value)}>
            Menu
          </button>
          <p className="text-xs uppercase tracking-[0.14em] text-slate-500">Simulated decisions · not a payment authorization</p>
          <div className="flex items-center gap-3 text-sm">
            <span className="hidden sm:inline">{session.full_name}</span>
            <span className="rounded-full bg-mist px-2 py-0.5 text-xs font-semibold">{session.role.replaceAll("_", " ")}</span>
            <button type="button" className="text-teal" onClick={logout}>
              Sign out
            </button>
          </div>
        </header>
        <main className="px-4 py-5 md:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
