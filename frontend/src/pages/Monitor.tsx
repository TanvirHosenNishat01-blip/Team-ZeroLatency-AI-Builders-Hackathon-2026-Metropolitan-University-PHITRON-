import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, num, token, when } from "../lib/api";
import { recommendationCopy, recommendationDetail, riskCopy } from "../lib/language";
import { Badge, Button, Card, PageHeader, Select, State, TextInput } from "../components/ui";

type Row = {
  transaction_id: string;
  external_id: string | null;
  amount: number;
  event_time: string;
  fraud_score: number;
  risk_level: string;
  recommendation: string;
  scoring_latency_ms: number;
  source: string;
};

const PAGE = 8;

export function Monitor() {
  const [paused, setPaused] = useState(false);
  const [queryText, setQueryText] = useState("");
  const [risk, setRisk] = useState("");
  const [page, setPage] = useState(0);
  const [openId, setOpenId] = useState<string | null>(null);
  const hold = useRef(false);
  hold.current = paused || Boolean(openId);
  const query = useQuery({
    queryKey: ["transactions"],
    queryFn: () => api<{ items: Row[] }>("/api/v1/transactions?limit=40"),
    refetchInterval: paused ? false : 8000,
  });
  const [live, setLive] = useState<Row[]>([]);
  const [streamError, setStreamError] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const run = async () => {
      try {
        const response = await fetch("/api/v1/transactions/stream", {
          headers: { Authorization: `Bearer ${token()}` },
          signal: controller.signal,
        });
        if (!response.ok || !response.body) throw new Error("Live stream is unavailable");
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
          const chunk = await reader.read();
          if (chunk.done) break;
          buffer += decoder.decode(chunk.value, { stream: true });
          const parts = buffer.split("\n\n");
          buffer = parts.pop() || "";
          for (const part of parts) {
            const line = part.split("\n").find((item) => item.startsWith("data: "));
            if (!line) continue;
            const row = JSON.parse(line.slice(6)) as Row;
            if (hold.current) continue;
            setLive((current) => [row, ...current.filter((item) => item.transaction_id !== row.transaction_id)].slice(0, 40));
          }
        }
      } catch (error) {
        if (!controller.signal.aborted) setStreamError(error instanceof Error ? error.message : "Stream failed");
      }
    };
    void run();
    return () => controller.abort();
  }, []);
  const rows = live.length ? live : query.data?.items || [];
  const filtered = useMemo(() => {
    const needle = queryText.trim().toLowerCase();
    return rows.filter((row) => {
      const id = (row.external_id || row.transaction_id).toLowerCase();
      if (needle && !id.includes(needle)) return false;
      if (risk && row.risk_level !== risk) return false;
      return true;
    });
  }, [rows, queryText, risk]);
  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE));
  const safePage = Math.min(page, pageCount - 1);
  const visible = filtered.slice(safePage * PAGE, safePage * PAGE + PAGE);
  return (
    <div>
      <PageHeader
        title="Live transactions"
        lede="These are simulated model recommendations, not payment authorizations. The score is not a calibrated fraud probability. Pause the feed before you open a row."
      />
      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <label className="block flex-1 text-sm">
          <span className="mb-1 block font-medium">Search</span>
          <TextInput value={queryText} placeholder="Reference" onChange={(event) => { setQueryText(event.target.value); setPage(0); }} />
        </label>
        <label className="block w-full text-sm sm:w-48">
          <span className="mb-1 block font-medium">Risk</span>
          <Select aria-label="Risk filter" value={risk} onChange={(event) => { setRisk(event.target.value); setPage(0); }}>
            <option value="">All risks</option>
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </Select>
        </label>
        <Button type="button" variant="ghost" aria-pressed={paused} onClick={() => setPaused((value) => !value)}>
          {paused ? "Resume live updates" : "Pause live updates"}
        </Button>
      </div>
      {streamError && <p className="mt-3 text-sm text-amber-800" role="status">Live updates are unavailable. Showing the latest stored transactions.</p>}
      <State
        loading={query.isLoading && rows.length === 0}
        error={query.error as Error | null}
        empty={!query.isLoading && rows.length === 0}
        emptyLabel="No transactions have been processed yet. Start a simulation to view live activity."
      >
        {filtered.length === 0 ? (
          <p className="mt-4 text-sm text-slate-600">No transactions match this search.</p>
        ) : (
          <Card className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <caption className="sr-only">Scored transactions</caption>
              <thead className="bg-mist text-[13px] text-slate-500">
                <tr>
                  {["Reference", "Amount", "When", "Score", "Risk", "Recommendation", ""].map((head) => (
                    <th key={head || "details"} className="px-3 py-2 font-medium">{head}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {visible.map((row) => {
                  const open = openId === row.transaction_id;
                  return (
                    <Fragment key={row.transaction_id}>
                      <tr className="border-t border-line">
                        <td className="px-3 py-2 font-mono text-xs">{row.external_id || row.transaction_id.slice(0, 8)}</td>
                        <td className="px-3 py-2 tabular">{num(row.amount, 2)}</td>
                        <td className="px-3 py-2">{when(row.event_time)}</td>
                        <td className="px-3 py-2 tabular">{num(row.fraud_score, 3)}</td>
                        <td className="px-3 py-2"><Badge tone={row.risk_level}>{riskCopy(row.risk_level)}</Badge></td>
                        <td className="px-3 py-2"><Badge tone={row.recommendation}>{recommendationCopy(row.recommendation)}</Badge></td>
                        <td className="px-3 py-2">
                          <button type="button" className="min-h-10 text-teal" aria-expanded={open} onClick={() => setOpenId(open ? null : row.transaction_id)}>
                            {open ? "Hide" : "Details"}
                          </button>
                        </td>
                      </tr>
                      {open && (
                        <tr className="border-t border-line bg-mist/60">
                          <td colSpan={7} className="px-3 py-3 text-sm text-slate-700">
                            <p>{recommendationDetail(row.recommendation)}</p>
                            <p className="mt-1">Score time {num(row.scoring_latency_ms, 1)} ms · source {row.source}. Anonymized features stay off this list.</p>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
            <div className="flex items-center justify-between px-3 py-2 text-sm text-slate-600">
              <span>Page {safePage + 1} of {pageCount}</span>
              <span className="flex gap-2">
                <Button type="button" variant="ghost" disabled={safePage === 0} onClick={() => setPage(safePage - 1)}>Previous</Button>
                <Button type="button" variant="ghost" disabled={safePage >= pageCount - 1} onClick={() => setPage(safePage + 1)}>Next</Button>
              </span>
            </div>
          </Card>
        )}
      </State>
    </div>
  );
}
