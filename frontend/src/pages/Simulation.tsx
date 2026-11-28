import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { Button, Card, Field, Select, TextInput } from "../components/ui";

type Status = { status: string; scenario?: string; scored?: number; volume?: number; seed?: number; labeled_as?: string; config?: Record<string, string> };

export function Simulation() {
  const client = useQueryClient();
  const status = useQuery({ queryKey: ["simulation"], queryFn: () => api<Status>("/api/v1/simulation/status"), refetchInterval: 2000 });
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
      <h1 className="font-serif text-3xl">Simulation lab</h1>
      <p className="mt-1 max-w-3xl rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-950">Everything on this page is a simulation. Scores still come from the real model. Labels are not chargebacks.</p>
      <Card className="mt-4 p-4 text-sm">
        <p>Status: {status.data?.status || "…"} {status.data?.scenario ? `· ${status.data.scenario}` : ""} {status.data?.scored != null ? `· ${status.data.scored}/${status.data.volume}` : ""}</p>
        <p className="mt-1 text-xs text-slate-500">Seed {status.data?.seed ?? "—"} · {status.data?.labeled_as || "simulation"}</p>
        {status.data?.config && <p className="mt-2 text-xs text-slate-600">{status.data.config.conditional_drift} {status.data.config.covariate_shift}</p>}
      </Card>
      <form
        className="mt-4 grid gap-3 md:grid-cols-3"
        onSubmit={(event) => {
          event.preventDefault();
          start.mutate();
        }}
      >
        <Field label="Scenario">
          <Select value={form.scenario} onChange={(event) => setForm({ ...form, scenario: event.target.value })}>
            <option value="baseline">Baseline replay</option>
            <option value="covariate_shift">Covariate shift (V1–V4 + 2)</option>
            <option value="conditional_drift">Conditional label drift</option>
            <option value="benchmark_replay">Chronological replay</option>
          </Select>
        </Field>
        <Field label="Mode">
          <Select value={form.mode} onChange={(event) => setForm({ ...form, mode: event.target.value })}>
            <option value="live">Live stream</option>
            <option value="offline_replay">Offline replay</option>
          </Select>
        </Field>
        <Field label="Seed"><TextInput value={form.seed} onChange={(event) => setForm({ ...form, seed: event.target.value })} /></Field>
        <Field label="Volume"><TextInput value={form.volume} onChange={(event) => setForm({ ...form, volume: event.target.value })} /></Field>
        <Field label="Fraud prevalence"><TextInput value={form.prevalence} onChange={(event) => setForm({ ...form, prevalence: event.target.value })} /></Field>
        <Field label="Label delay (seconds)"><TextInput value={form.label_delay_seconds} onChange={(event) => setForm({ ...form, label_delay_seconds: event.target.value })} /></Field>
        <div className="flex items-end gap-2">
          <Button type="submit" disabled={start.isPending}>Start</Button>
          <Button type="button" variant="ghost" onClick={() => stop.mutate()}>Stop</Button>
        </div>
      </form>
      {(start.error || stop.error) && <p role="alert" className="mt-3 text-sm text-red-700">{((start.error || stop.error) as Error).message}</p>}
    </div>
  );
}
