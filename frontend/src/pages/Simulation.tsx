import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { scenarioCopy } from "../lib/language";
import { Button, Card, Disclosure, Field, PageHeader, Select, TextInput } from "../components/ui";

type Status = { status: string; scenario?: string; scored?: number; volume?: number; seed?: number; labeled_as?: string; config?: Record<string, string> };

export function Simulation() {
  const client = useQueryClient();
  const status = useQuery({
    queryKey: ["simulation"],
    queryFn: () => api<Status>("/api/v1/simulation/status"),
    refetchInterval: (current) => (current.state.data?.status === "running" ? 2000 : false),
  });
  const [form, setForm] = useState({ seed: "42", scenario: "baseline", volume: "30", prevalence: "0.08", label_delay_seconds: "20", per_second: "8", mode: "live" });
  const start = useMutation({
    mutationFn: () =>
      api("/api/v1/simulation/start", {
        method: "POST",
        body: JSON.stringify({
          seed: Number(form.seed),
          scenario: form.scenario,
          volume: Number(form.volume),
          prevalence: Number(form.prevalence),
          label_delay_seconds: Number(form.label_delay_seconds),
          per_second: Number(form.per_second),
          mode: form.mode,
        }),
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["simulation"] }),
  });
  const stop = useMutation({
    mutationFn: () => api("/api/v1/simulation/stop", { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["simulation"] }),
  });
  return (
    <div>
      <PageHeader
        title="Simulation lab"
        lede="Everything started here is labeled as a simulation. Scores still come from the real model. Released labels are not chargebacks."
      />
      <Card className="mt-4 p-4 text-sm">
        <p>Status: {status.data?.status || "…"} {status.data?.scenario ? `· ${status.data.scenario}` : ""} {status.data?.scored != null ? `· ${status.data.scored}/${status.data.volume}` : ""}</p>
        <p className="mt-1 text-xs text-slate-500">Seed {status.data?.seed ?? "—"} · {status.data?.labeled_as || "simulation"}</p>
        {status.data?.config && <p className="mt-2 text-xs text-slate-600">{status.data.config.conditional_drift} {status.data.config.covariate_shift}</p>}
      </Card>
      <div className="mt-4 grid gap-3 md:grid-cols-2">
        {[
          ["baseline", "Baseline replay", "Show ordinary scoring on a mixed sample."],
          ["covariate_shift", "Shifted inputs", "Show a change in the payment pattern."],
          ["conditional_drift", "Changed labels", "Show labels that no longer match the old pattern."],
          ["benchmark_replay", "Chronological replay", "Replay the earliest rows in order."],
        ].map(([value, title, body]) => (
          <button
            key={value}
            type="button"
            aria-pressed={form.scenario === value}
            className={`rounded-xl border p-4 text-left ${form.scenario === value ? "border-teal bg-white" : "border-line bg-white"}`}
            onClick={() => setForm({ ...form, scenario: value })}
          >
            <span className="block font-semibold">{title}</span>
            <span className="mt-1 block text-sm text-slate-600">{body}</span>
          </button>
        ))}
      </div>
      <form
        className="mt-4 grid gap-3 md:grid-cols-3"
        onSubmit={(event) => {
          event.preventDefault();
          start.mutate();
        }}
      >
        <Field label="Scenario" hint={scenarioCopy(form.scenario)}>
          <Select value={form.scenario} onChange={(event) => setForm({ ...form, scenario: event.target.value })}>
            <option value="baseline">Baseline replay</option>
            <option value="covariate_shift">Shifted inputs</option>
            <option value="conditional_drift">Changed labels</option>
            <option value="benchmark_replay">Chronological replay</option>
          </Select>
        </Field>
        <Field label="Mode" hint={form.mode === "live" ? "Scores appear on the live page as they finish." : "Scores the whole batch, then finishes."}>
          <Select value={form.mode} onChange={(event) => setForm({ ...form, mode: event.target.value })}>
            <option value="live">Live stream</option>
            <option value="offline_replay">Offline replay</option>
          </Select>
        </Field>
        <Field label="How many payments"><TextInput value={form.volume} onChange={(event) => setForm({ ...form, volume: event.target.value })} /></Field>
        <div className="md:col-span-3">
          <Disclosure title="Advanced simulation settings">
            <div className="grid gap-3 md:grid-cols-2">
              <Field label="Seed"><TextInput value={form.seed} onChange={(event) => setForm({ ...form, seed: event.target.value })} /></Field>
              <Field label="Fraud share in the sample" hint="A control for the demo. It is higher than the dataset's natural rate."><TextInput value={form.prevalence} onChange={(event) => setForm({ ...form, prevalence: event.target.value })} /></Field>
              <Field label="Label delay (seconds)"><TextInput value={form.label_delay_seconds} onChange={(event) => setForm({ ...form, label_delay_seconds: event.target.value })} /></Field>
              <Field label="Payments per second"><TextInput value={form.per_second} onChange={(event) => setForm({ ...form, per_second: event.target.value })} /></Field>
            </div>
          </Disclosure>
        </div>
        <div className="flex items-end gap-2">
          <Button type="submit" disabled={start.isPending || status.data?.status === "running"}>{start.isPending ? "Starting…" : "Start simulation"}</Button>
          <Button type="button" variant="ghost" onClick={() => stop.mutate()} disabled={stop.isPending}>Stop simulation</Button>
        </div>
      </form>
      {(start.error || stop.error) && <p role="alert" className="mt-3 text-sm text-red-700">{((start.error || stop.error) as Error).message}</p>}
    </div>
  );
}
