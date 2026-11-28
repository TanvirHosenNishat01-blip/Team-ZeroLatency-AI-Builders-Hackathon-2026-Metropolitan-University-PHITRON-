import { NavLink, Navigate, Outlet } from "react-router-dom";
import { useEffect, useState } from "react";
import { useAuth } from "../lib/auth";
import { roleLabel } from "../lib/language";
import { useView } from "../lib/view";

type Item = { to: string; label: string; roles: string[]; icon: IconName };
type IconName = "home" | "pulse" | "case" | "explain" | "drift" | "chart" | "clock" | "lab" | "shield" | "book";

const GROUPS: { title: string; items: Item[] }[] = [
  {
    title: "Workspace",
    items: [
      { to: "/", label: "Overview", roles: ["payment_ops", "fraud_analyst", "ml_engineer"], icon: "home" },
      { to: "/monitor", label: "Live transactions", roles: ["payment_ops", "fraud_analyst", "ml_engineer"], icon: "pulse" },
      { to: "/investigations", label: "Investigations", roles: ["payment_ops", "fraud_analyst", "ml_engineer"], icon: "case" },
    ],
  },
  {
    title: "Intelligence",
    items: [
      { to: "/explain", label: "Explanations", roles: ["fraud_analyst", "ml_engineer"], icon: "explain" },
      { to: "/drift", label: "Drift monitor", roles: ["ml_engineer"], icon: "drift" },
      { to: "/performance", label: "Model performance", roles: ["ml_engineer"], icon: "chart" },
    ],
  },
  {
    title: "System",
    items: [
      { to: "/latency", label: "Latency & health", roles: ["payment_ops", "fraud_analyst", "ml_engineer"], icon: "clock" },
      { to: "/simulation", label: "Simulation lab", roles: ["payment_ops", "ml_engineer"], icon: "lab" },
      { to: "/governance", label: "Governance", roles: ["ml_engineer"], icon: "shield" },
    ],
  },
  {
    title: "Resources",
    items: [{ to: "/research", label: "Research", roles: ["payment_ops", "fraud_analyst", "ml_engineer"], icon: "book" }],
  },
];

export function Shell() {
  const { session, logout } = useAuth();
  const { advanced, setAdvanced } = useView();
  const [open, setOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => sessionStorage.getItem("fp_nav_collapsed") === "1");
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  if (!session) return <Navigate to="/login" replace />;
  const toggleCollapsed = () => {
    setCollapsed((value) => {
      sessionStorage.setItem("fp_nav_collapsed", value ? "0" : "1");
      return !value;
    });
  };
  return (
    <div className={collapsed ? "min-h-screen md:grid md:grid-cols-[4.5rem_1fr]" : "min-h-screen md:grid md:grid-cols-[15.5rem_1fr]"}>
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2">
        Skip to content
      </a>
      {open && <button type="button" className="fixed inset-0 z-30 bg-slate-900/40 md:hidden" aria-label="Close menu" onClick={() => setOpen(false)} />}
      <aside id="primary-nav" className={`${open ? "fixed inset-y-0 left-0 z-40 w-64" : "hidden"} overflow-y-auto border-r border-white/10 bg-navy text-white md:static md:block md:w-auto`}>
        <div className={`flex items-center justify-between px-4 py-4 ${collapsed ? "md:px-2" : ""}`}>
          <div className={collapsed ? "md:sr-only" : ""}>
            <p className="font-serif text-2xl leading-none">FraudPulse</p>
            <p className="mt-1 text-xs text-teal-200">LatencyZero · demo</p>
          </div>
          <button type="button" className="min-h-11 rounded-md px-3 text-sm text-white md:hidden" onClick={() => setOpen(false)}>
            Close
          </button>
          <button type="button" className="hidden rounded-md px-2 py-1 text-xs text-slate-300 hover:bg-white/10 md:inline" onClick={toggleCollapsed} aria-pressed={collapsed}>
            {collapsed ? "Expand" : "Collapse"}
          </button>
        </div>
        <nav className="flex flex-col gap-4 px-3 pb-6" aria-label="Primary">
          {GROUPS.map((group) => {
            const items = group.items.filter((item) => item.roles.includes(session.role));
            if (items.length === 0) return null;
            return (
              <div key={group.title}>
                <p className={`px-3 pb-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400 ${collapsed ? "md:sr-only" : ""}`}>{group.title}</p>
                {items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={() => setOpen(false)}
                    title={item.label}
                    className={({ isActive }) =>
                      `flex min-h-11 items-center gap-3 rounded-md px-3 py-2 text-sm ${isActive ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"}`
                    }
                  >
                    <Icon name={item.icon} />
                    <span className={collapsed ? "md:sr-only" : ""}>{item.label}</span>
                  </NavLink>
                ))}
              </div>
            );
          })}
        </nav>
      </aside>
      <div className="min-w-0">
        <header className="flex items-center justify-between gap-3 border-b border-line bg-white px-4 py-3 md:px-6">
          <button className="min-h-11 rounded-md border border-line px-3 text-sm md:hidden" type="button" aria-expanded={open} aria-controls="primary-nav" onClick={() => setOpen((value) => !value)}>
            {open ? "Close" : "Menu"}
          </button>
          <p className="hidden text-sm text-slate-500 sm:block">Simulated decisions · not a payment authorization</p>
          <div className="ml-auto flex items-center gap-2 text-sm sm:gap-3">
            <button
              type="button"
              className="min-h-11 rounded-md border border-line px-3 text-ink"
              aria-pressed={advanced}
              onClick={() => setAdvanced(!advanced)}
            >
              {advanced ? "Advanced view" : "Simple view"}
            </button>
            <span className="hidden md:inline">{session.full_name}</span>
            <span className="hidden rounded-full bg-mist px-2 py-0.5 text-xs font-semibold text-ink sm:inline">{roleLabel(session.role)}</span>
            <button type="button" className="min-h-11 whitespace-nowrap text-teal" onClick={logout}>
              Sign out
            </button>
          </div>
        </header>
        <main id="content" className="px-4 py-6 md:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function Icon({ name }: { name: IconName }) {
  const common = { width: 16, height: 16, viewBox: "0 0 16 16", fill: "none", stroke: "currentColor", strokeWidth: 1.5, "aria-hidden": true as const };
  if (name === "home") return <svg {...common}><path d="M3 7.5 8 3l5 4.5V13H3V7.5Z" /></svg>;
  if (name === "pulse") return <svg {...common}><path d="M2 8h3l1.5-3 2 6L10 8h4" /></svg>;
  if (name === "case") return <svg {...common}><path d="M3 5h10v8H3zM6 5V3.5h4V5" /></svg>;
  if (name === "explain") return <svg {...common}><path d="M4 12V4h5l3 3v5H4zM9 4v3h3" /></svg>;
  if (name === "drift") return <svg {...common}><path d="M2 11c2-4 3-4 4.5-1S9 12 11 8s2-1 3 1" /></svg>;
  if (name === "chart") return <svg {...common}><path d="M3 13V8M8 13V4M13 13V6" /></svg>;
  if (name === "clock") return <svg {...common}><circle cx="8" cy="8" r="5" /><path d="M8 5.5V8l2 1.5" /></svg>;
  if (name === "lab") return <svg {...common}><path d="M6 2.5v5L3.5 13h9L10 7.5v-5M5.5 2.5h5" /></svg>;
  if (name === "shield") return <svg {...common}><path d="M8 2.5 13 4.5v4c0 3-2 4.8-5 5.5-3-.7-5-2.5-5-5.5v-4L8 2.5Z" /></svg>;
  return <svg {...common}><path d="M4 2.5h6l2 2V13H4zM5.5 8h5M5.5 10.5h4" /></svg>;
}
