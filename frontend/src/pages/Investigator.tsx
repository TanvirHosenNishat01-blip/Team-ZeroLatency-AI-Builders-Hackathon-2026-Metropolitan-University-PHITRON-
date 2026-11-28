import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, num, when } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Badge, Button, Card, Field, Select, State, TextInput } from "../components/ui";

const STATUSES = ["New", "Under Investigation", "Confirmed Fraud", "Legitimate Transaction", "Escalated", "Closed"];

type Alert = {
  alert_id: string;
  transaction_id: string;
  external_id: string | null;
  amount: number;
  score: number;
  risk_level: string;
  status: string;
  created_at: string;
};

type Detail = Alert & {
  notes: { id: string; body: string; created_at: string }[];
  verified_label: { label: number; pending: boolean; is_simulation: boolean; source: string } | null;
  explanation_status: string | null;
};

export function Investigator() {
  const { session } = useAuth();
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [nextStatus, setNextStatus] = useState("Under Investigation");
  const client = useQueryClient();
  const canEdit = session?.role === "fraud_analyst" || session?.role === "ml_engineer";
  const list = useQuery({
    queryKey: ["alerts", status],
    queryFn: () => api<{ items: Alert[]; total: number; capacity: { admitted: number; cap: number; overflow: number; policy: string } }>(
      `/api/v1/alerts?limit=100${status ? `&status=${encodeURIComponent(status)}` : ""}`,
    ),
  });
  const detail = useQuery({
    queryKey: ["alert", selected],
    queryFn: () => api<Detail>(`/api/v1/alerts/${selected}`),
    enabled: Boolean(selected),
  });
  useEffect(() => {
    if (detail.data?.status) setNextStatus(detail.data.status);
  }, [detail.data?.alert_id, detail.data?.status]);
  const save = useMutation({
    mutationFn: () =>
      api(`/api/v1/alerts/${selected}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus, note: note || undefined }),
      }),
    onSuccess: async () => {
      setNote("");
      await client.invalidateQueries({ queryKey: ["alerts"] });
      await client.invalidateQueries({ queryKey: ["alert", selected] });
    },
  });
  return (
    <div>
      <h1 className="font-serif text-3xl">Investigation queue</h1>
      <p className="mt-1 max-w-3xl text-sm text-slate-600">Ranked by score. Analyst status is separate from a chargeback label. The cap is enforced in the database, and active cases are not evicted.</p>
      <div className="mt-4 max-w-xs">
        <Field label="Status filter">
          <Select aria-label="Status filter" value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All admitted</option>
            {STATUSES.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </Select>
        </Field>
      </div>
      <State loading={list.isLoading} error={list.error as Error | null} empty={!list.isLoading && list.data?.items.length === 0}>
        {list.data && (
          <p className="mt-3 text-sm text-slate-600">
            {list.data.capacity.admitted}/{list.data.capacity.cap} admitted today · {list.data.capacity.overflow} overflow. {list.data.capacity.policy}
          </p>
        )}
        <div className="mt-3 grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
          <Card className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-mist text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  {["Case", "Amount", "Score", "Risk", "Status"].map((head) => (
                    <th key={head} className="px-3 py-2 font-medium">{head}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {list.data?.items.map((alert) => (
                  <tr key={alert.alert_id} className="border-t border-line">
                    <td className="px-3 py-2">
                      <button type="button" className="text-left text-teal" onClick={() => setSelected(alert.alert_id)}>
                        {alert.external_id || alert.alert_id.slice(0, 8)}
                      </button>
                    </td>
                    <td className="px-3 py-2 tabular">{num(alert.amount, 2)}</td>
                    <td className="px-3 py-2 tabular">{num(alert.score, 4)}</td>
                    <td className="px-3 py-2"><Badge tone={alert.risk_level}>{alert.risk_level}</Badge></td>
                    <td className="px-3 py-2">{alert.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          <Card className="p-4">
            {!selected && <p className="text-sm text-slate-600">Select a case.</p>}
            {detail.isLoading && <p className="text-sm">Loading case…</p>}
            {detail.error && <p role="alert" className="text-sm text-red-700">{(detail.error as Error).message}</p>}
            {detail.data && (
              <div className="space-y-3 text-sm">
                <p className="font-semibold">Score {num(detail.data.score, 4)}</p>
                <p>Explanation: {detail.data.explanation_status || "not queued"}</p>
                <p>
                  Verified label:{" "}
                  {detail.data.verified_label
                    ? `${detail.data.verified_label.label === 1 ? "fraud" : "legitimate"}${detail.data.verified_label.pending ? " (pending)" : ""}${detail.data.verified_label.is_simulation ? " · simulation" : ""}`
                    : "none — analyst status does not create one"}
                </p>
                <ul className="space-y-2">
                  {detail.data.notes.map((item) => (
                    <li key={item.id} className="rounded-md bg-mist px-2 py-1">
                      {item.body}
                      <span className="mt-1 block text-xs text-slate-500">{when(item.created_at)}</span>
                    </li>
                  ))}
                </ul>
                {canEdit ? (
                  <form
                    className="space-y-2"
                    onSubmit={(event) => {
                      event.preventDefault();
                      save.mutate();
                    }}
                  >
                    <Field label="Status">
                      <Select value={nextStatus} onChange={(event) => setNextStatus(event.target.value)}>
                        {STATUSES.map((item) => (
                          <option key={item}>{item}</option>
                        ))}
                      </Select>
                    </Field>
                    <Field label="Note">
                      <TextInput value={note} onChange={(event) => setNote(event.target.value)} />
                    </Field>
                    <Button type="submit" disabled={save.isPending}>Save case</Button>
                    {save.error && <p role="alert" className="text-red-700">{(save.error as Error).message}</p>}
                  </form>
                ) : (
                  <p className="text-xs text-slate-500">This role can read the queue. Status changes belong to an analyst.</p>
                )}
              </div>
            )}
          </Card>
        </div>
      </State>
    </div>
  );
}
