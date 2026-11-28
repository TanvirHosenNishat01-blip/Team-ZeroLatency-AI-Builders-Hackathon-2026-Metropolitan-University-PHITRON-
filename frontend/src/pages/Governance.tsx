import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, num } from "../lib/api";
import { Button, Card, Field, TextInput } from "../components/ui";

type Model = { id: string; version: string; status: string; threshold: number; data_source: string; promotion_report: { beats_champion_validation_pr_auc?: boolean | null; population_note?: string } | null };
type Audit = { id: string; action: string; entity_type: string; created_at: string; detail: Record<string, unknown> };

export function Governance() {
  const client = useQueryClient();
  const settings = useQuery({ queryKey: ["settings"], queryFn: () => api<Record<string, number | string>>("/api/v1/settings") });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api<{ items: Model[] }>("/api/v1/models") });
  const users = useQuery({ queryKey: ["users"], queryFn: () => api<{ items: { email: string; role: string; full_name: string }[] }>("/api/v1/users") });
  const audit = useQuery({ queryKey: ["audit"], queryFn: () => api<{ items: Audit[] }>("/api/v1/audit?limit=12") });
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [reason, setReason] = useState("Review after a sentinel flag");
  const [weaker, setWeaker] = useState(false);
  const [population, setPopulation] = useState(false);
  const save = useMutation({
    mutationFn: () => api("/api/v1/settings", { method: "PATCH", body: JSON.stringify(coerce(draft)) }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["settings"] }),
  });
  const retune = useMutation({
    mutationFn: () => api("/api/v1/settings/retune-threshold", { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["settings"] }),
  });
  const retrain = useMutation({
    mutationFn: (benchmark: boolean) => api("/api/v1/models/retrain", { method: "POST", body: JSON.stringify({ reason, max_rounds: 60, use_benchmark_training_set: benchmark }) }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["models"] }),
  });
  const promote = useMutation({
    mutationFn: (id: string) => api(`/api/v1/models/${id}/promote`, { method: "POST", body: JSON.stringify({ acknowledge_weaker_candidate: weaker, acknowledge_different_population: population, note: reason }) }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["models"] }),
  });
  const rollback = useMutation({
    mutationFn: (id: string) => api(`/api/v1/models/${id}/rollback`, { method: "POST" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["models"] }),
  });
  return (
    <div>
      <h1 className="font-serif text-3xl">Governance</h1>
      <p className="mt-1 max-w-3xl text-sm text-slate-600">A candidate is never promoted by the sentinel. A person has to approve it. Rollback restores an archived champion.</p>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <p className="font-semibold">Operating settings</p>
          {settings.data && (
            <form
              className="mt-3 grid gap-2"
              onSubmit={(event) => {
                event.preventDefault();
                save.mutate();
              }}
            >
              {["fn_cost", "fp_cost", "decision_threshold", "daily_alert_cap", "psi_moderate", "psi_significant", "operational_timezone"].map((key) => (
                <Field key={key} label={key}>
                  <TextInput
                    value={draft[key] ?? String(settings.data?.[key] ?? "")}
                    onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
                  />
                </Field>
              ))}
              <div className="flex gap-2">
                <Button type="submit" disabled={save.isPending}>Save</Button>
                <Button type="button" variant="ghost" onClick={() => retune.mutate()}>Retune on validation scores</Button>
              </div>
              {(save.error || retune.error) && <p role="alert" className="text-sm text-red-700">{((save.error || retune.error) as Error).message}</p>}
            </form>
          )}
        </Card>
        <Card className="p-4 text-sm">
          <p className="font-semibold">Candidate</p>
          <Field label="Reason">
            <TextInput value={reason} onChange={(event) => setReason(event.target.value)} />
          </Field>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button type="button" onClick={() => retrain.mutate(false)}>Retrain on mature labels</Button>
            <Button type="button" variant="ghost" onClick={() => retrain.mutate(true)}>Retrain on benchmark split</Button>
          </div>
          <label className="mt-3 flex items-center gap-2"><input type="checkbox" checked={weaker} onChange={(event) => setWeaker(event.target.checked)} /> Acknowledge a weaker validation PR-AUC</label>
          <label className="mt-1 flex items-center gap-2"><input type="checkbox" checked={population} onChange={(event) => setPopulation(event.target.checked)} /> Acknowledge a different population</label>
          {retrain.error && <p role="alert" className="mt-2 text-red-700">{(retrain.error as Error).message}</p>}
          <ul className="mt-4 space-y-2">
            {models.data?.items.map((model) => (
              <li key={model.id} className="rounded-md border border-line p-2">
                <p className="font-medium">{model.version}</p>
                <p className="text-xs text-slate-500">{model.status} · {model.data_source} · threshold {num(model.threshold, 4)}</p>
                {model.promotion_report?.population_note && <p className="text-xs">{model.promotion_report.population_note}</p>}
                <div className="mt-2 flex gap-2">
                  {model.status !== "champion" && <Button type="button" onClick={() => promote.mutate(model.id)}>Promote</Button>}
                  {model.status === "archived" && <Button type="button" variant="ghost" onClick={() => rollback.mutate(model.id)}>Roll back to this</Button>}
                </div>
              </li>
            ))}
          </ul>
          {(promote.error || rollback.error) && <p role="alert" className="mt-2 text-red-700">{((promote.error || rollback.error) as Error).message}</p>}
        </Card>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card className="p-4 text-sm">
          <p className="font-semibold">Demo users</p>
          <ul className="mt-2 space-y-1">
            {users.data?.items.map((user) => (
              <li key={user.email}>{user.full_name} · {user.role} · {user.email}</li>
            ))}
          </ul>
        </Card>
        <Card className="p-4 text-sm">
          <p className="font-semibold">Audit log</p>
          <ul className="mt-2 space-y-1">
            {audit.data?.items.map((row) => (
              <li key={row.id}>{row.action} · {row.entity_type} · {row.created_at}</li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}

function coerce(draft: Record<string, string>) {
  const out: Record<string, string | number> = {};
  for (const [key, value] of Object.entries(draft)) {
    if (value === "") continue;
    out[key] = key === "operational_timezone" ? value : Number(value);
  }
  return out;
}
