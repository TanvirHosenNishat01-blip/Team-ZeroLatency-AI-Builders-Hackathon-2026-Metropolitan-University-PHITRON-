import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { App } from "../App";
import { AuthProvider } from "../lib/auth";

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("frontend", () => {
  it("shows demo accounts and blocks the app until sign-in", async () => {
    renderAt("/");
    expect(await screen.findByRole("heading", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.getByText(/ml@fraudpulse.local/)).toBeInTheDocument();
  });

  it("navigates an ML session and renders overview numbers from the API", async () => {
    sessionStorage.setItem(
      "fp_session",
      JSON.stringify({ token: "t", email: "ml@fraudpulse.local", full_name: "Demo ML Engineer", role: "ml_engineer" }),
    );
    sessionStorage.setItem("fp_token", "t");
    const payload = {
      processed_transactions: 12,
      flagged_high_or_critical: 2,
      analyst_confirmed_fraud: 1,
      pending_investigations: 1,
      observed_missed_fraud_amount: 40,
      estimated_avoided_loss_amount: 80,
      loss_note: "estimate",
      model: { loaded: true, version: "xgboost_standard-v1" },
      drift: { status: "stable", recommendation: "hold" },
      p95_scoring_latency_ms: 9.5,
      p95_note: "service",
      queue: { admitted: 2, cap: 100, utilization: 0.02, overflow_today: 0, operational_date: "2026-11-28" },
      estimated_investigation_hours: 0.67,
      investigation_hours_note: "estimate",
      by_source: { api: 12 },
      pending_labels: 0,
      redis: "ok",
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo) => {
        const url = String(input);
        if (url.includes("/analytics/overview")) return json(payload);
        if (url.includes("/alerts")) return json({ items: [], total: 0, capacity: { admitted: 0, cap: 100, overflow: 0, policy: "cap" } });
        return json({});
      }),
    );
    renderAt("/");
    expect(await screen.findByText("xgboost_standard-v1")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(document.querySelectorAll("[data-kpi]")).toHaveLength(4);
    const more = screen.getByText("More operating figures").closest("details");
    expect(more).not.toHaveAttribute("open");
    await userEvent.click(screen.getByText("More operating figures"));
    expect(more).toHaveAttribute("open");
    expect(screen.getByText(/Estimated avoided loss/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Simple view" }));
    expect(screen.getByRole("button", { name: "Advanced view" })).toHaveAttribute("aria-pressed", "true");
    expect(sessionStorage.getItem("fp_view")).toBe("advanced");
    await userEvent.click(screen.getByRole("link", { name: "Investigations" }));
    expect(await screen.findByText("Nothing here yet.")).toBeInTheDocument();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it("marks measured latency inside or outside the 50 ms target", async () => {
    sessionStorage.setItem(
      "fp_session",
      JSON.stringify({ token: "t", email: "ml@fraudpulse.local", full_name: "Demo ML Engineer", role: "ml_engineer" }),
    );
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        json({
          target_p95_ms: 50,
          items: [
            { id: "a", stage: "full_http", batch_size: 100, concurrency: 1, n: 200, created_at: "2026-11-28T10:43:36Z", median_ms: 24.72, p95_ms: 27.96, p99_ms: 83.79, max_ms: 90.6, tps: 3837, failure_rate: 0 },
            { id: "b", stage: "full_http", batch_size: 100, concurrency: 1, n: 25, created_at: "2026-11-28T09:24:00Z", median_ms: 72.28, p95_ms: 82.23, p99_ms: 87.58, max_ms: 88.86, tps: 13.6, failure_rate: 0 },
          ],
        }),
      ),
    );
    renderAt("/latency");
    expect(await screen.findByText("inside")).toBeInTheDocument();
    expect(screen.getByText("outside")).toBeInTheDocument();
    expect(screen.getAllByText("full_http")).toHaveLength(2);
    expect(screen.getByText("27.96")).toBeInTheDocument();
    expect(screen.getByText("82.23")).toBeInTheDocument();
    expect(screen.getByText("200")).toBeInTheDocument();
    expect(screen.getAllByText(/Dhaka/).length).toBeGreaterThan(0);
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it("lets a reader pause live transactions", async () => {
    sessionStorage.setItem(
      "fp_session",
      JSON.stringify({ token: "t", email: "ops@fraudpulse.local", full_name: "Demo Payment Operations", role: "payment_ops" }),
    );
    vi.stubGlobal("fetch", vi.fn(async () => json({ items: [] })));
    renderAt("/monitor");
    const pause = await screen.findByRole("button", { name: "Pause live updates" });
    await userEvent.click(pause);
    expect(screen.getByRole("button", { name: "Resume live updates" })).toBeInTheDocument();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it("hides model administration from a fraud analyst", async () => {
    sessionStorage.setItem(
      "fp_session",
      JSON.stringify({ token: "t", email: "analyst@fraudpulse.local", full_name: "Demo Analyst", role: "fraud_analyst" }),
    );
    vi.stubGlobal("fetch", vi.fn(async () => json({ items: [], total: 0, capacity: { admitted: 0, cap: 100, overflow: 0, policy: "cap" } })));
    renderAt("/investigations");
    expect(await screen.findByRole("link", { name: "Investigations" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Explanations" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Governance" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Drift monitor" })).not.toBeInTheDocument();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it("shows an error state when the API fails", async () => {
    sessionStorage.setItem(
      "fp_session",
      JSON.stringify({ token: "t", email: "ops@fraudpulse.local", full_name: "Demo Payment Operations", role: "payment_ops" }),
    );
    vi.stubGlobal("fetch", vi.fn(async () => json({ error: { code: "down", message: "Overview unavailable" } }, 500)));
    renderAt("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("Overview unavailable");
    expect(screen.queryByRole("link", { name: "Governance" })).not.toBeInTheDocument();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });
});

function json(body: unknown, status = 200) {
  return { ok: status < 400, status, json: async () => body };
}
