import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, num, token, when } from "../lib/api";
import { Badge, Card, State } from "../components/ui";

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

export function Monitor() {
  const query = useQuery({
    queryKey: ["transactions"],
    queryFn: () => api<{ items: Row[] }>("/api/v1/transactions?limit=40"),
    refetchInterval: 4000,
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
  return (
    <div>
      <h1 className="font-serif text-3xl">Live transaction monitor</h1>
      <p className="mt-1 text-sm text-slate-600">Server-sent events, with a polled table if the stream is quiet. Scores are from the loaded model.</p>
      {streamError && <p className="mt-2 text-sm text-amber-800">Stream: {streamError}. Showing the latest stored transactions.</p>}
      <State loading={query.isLoading} error={query.error as Error | null} empty={!query.isLoading && rows.length === 0}>
        <Card className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <caption className="sr-only">Scored transactions</caption>
            <thead className="bg-mist text-xs uppercase tracking-wide text-slate-500">
              <tr>
                {["Id", "Amount", "Time", "Score", "Risk", "Decision", "Latency", "Source"].map((head) => (
                  <th key={head} className="px-3 py-2 font-medium">{head}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.transaction_id} className="border-t border-line">
                  <td className="px-3 py-2 font-mono text-xs">{row.external_id || row.transaction_id.slice(0, 8)}</td>
                  <td className="px-3 py-2 tabular">{num(row.amount, 2)}</td>
                  <td className="px-3 py-2">{when(row.event_time)}</td>
                  <td className="px-3 py-2 tabular">{num(row.fraud_score, 4)}</td>
                  <td className="px-3 py-2"><Badge tone={row.risk_level}>{row.risk_level}</Badge></td>
                  <td className="px-3 py-2"><Badge tone={row.recommendation}>{row.recommendation}</Badge></td>
                  <td className="px-3 py-2 tabular">{num(row.scoring_latency_ms, 1)} ms</td>
                  <td className="px-3 py-2">{row.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </State>
    </div>
  );
}
