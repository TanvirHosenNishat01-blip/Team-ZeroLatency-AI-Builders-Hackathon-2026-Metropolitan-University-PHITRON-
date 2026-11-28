import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, num, when } from "../lib/api";
import { useAuth } from "../lib/auth";
import { explanationStatus } from "../lib/language";
import { Badge, Button, Card, Disclosure, Field, PageHeader, Select, State, TextInput } from "../components/ui";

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
      <PageHeader
        title="Investigations"
        lede="Cases are ordered by score. Changing a status records an analyst decision. It does not create a chargeback, and it does not remove another open case."
      />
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
          <Card className="mt-4 p-4 text-sm">
            <p className="font-semibold">Investigation capacity today</p>
            <p className="mt-1 text-slate-600">{list.data.capacity.admitted} of {list.data.capacity.cap} slots used. {list.data.capacity.overflow} payments were recorded past the limit and were not added to this queue.</p>
            <div className="mt-3 h-2 rounded-full bg-mist" role="img" aria-label={`${list.data.capacity.admitted} of ${list.data.capacity.cap} slots used`}>
              <div className="h-2 rounded-full bg-teal" style={{ width: `${Math.min(100, (list.data.capacity.admitted / Math.max(list.data.capacity.cap, 1)) * 100)}%` }} />
            </div>
          </Card>
        )}
        {list.data && list.data.items.length > 0 && (
          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            <Card className="p-4 text-sm"><p className="text-slate-500">Open cases in this list</p><p className="mt-1 text-2xl font-semibold tabular">{list.data.items.filter((item) => item.status !== "Closed").length}</p></Card>
            <Card className="p-4 text-sm"><p className="text-slate-500">High or critical</p><p className="mt-1 text-2xl font-semibold tabular">{list.data.items.filter((item) => item.risk_level === "high" || item.risk_level === "critical").length}</p></Card>
            <Card className="p-4 text-sm"><p className="text-slate-500">Analyst decision</p><p className="mt-1 text-sm leading-relaxed">A status here is not a verified fraud label.</p></Card>
          </div>
        )}
        <div className="mt-3 grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
          <Card className="md:hidden">
            <ul>
              {list.data?.items.map((alert) => (
                <li key={alert.alert_id} className="border-t border-line px-3 py-3 text-sm first:border-t-0">
                  <button type="button" className="min-h-11 text-left font-medium text-teal" onClick={() => setSelected(alert.alert_id)}>
                    {alert.external_id || alert.alert_id.slice(0, 8)}
                  </button>
                  <p className="mt-1 flex flex-wrap items-center gap-2">
                    <span className="tabular">{num(alert.amount, 2)}</span>
                    <span className="tabular">score {num(alert.score, 3)}</span>
                    <Badge tone={alert.risk_level}>{alert.risk_level}</Badge>
                    <span>{alert.status}</span>
                  </p>
                </li>
              ))}
            </ul>
          </Card>
          <Card className="hidden overflow-x-auto md:block">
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
                <p className="font-semibold">Risk score {num(detail.data.score, 3)}</p>
                <p>{explanationStatus(detail.data.explanation_status)}</p>
                <Disclosure title="Technical explanation status">
                  <p>Stored status: {detail.data.explanation_status || "not queued"}.</p>
                </Disclosure>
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
