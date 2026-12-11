import { Badge, Button, Card } from "@/components/ui";
import { BarList } from "@/components/charts";
import { api } from "@/lib/api";
import { titleCase } from "@/lib/format";
import { Loadable, Table, Td, Th, useFlash, useLoad } from "./common";

const toRows = (o: Record<string, number> = {}) => Object.entries(o).map(([k, v]) => ({ label: titleCase(k), count: v }));
const pct = (x: number | null) => (x == null ? "—" : `${Math.round(x * 1000) / 10}%`);

export default function Overview({ canSystem }: { canSystem: boolean }) {
  const { data, err, reload } = useLoad<any>(canSystem ? "/api/admin/analytics" : null);
  const f = useFlash();
  const job = (j: string) => f.run(() => api(`/api/admin/jobs/${j}`, { method: "POST" }), (r) => `${j} finished: ${JSON.stringify(r).slice(0, 300)}`).then(reload);
  const jobs = (
    <Card className="p-4">
      <h3 className="font-semibold">Background jobs</h3>
      <p className="mb-3 text-xs text-slate-500">These also run on schedule (Celery beat or the in-process scheduler). Run them now to test.</p>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => job("run-cycle")}>Run notification cycle</Button>
        <Button variant="outline" onClick={() => job("reindex")}>Rebuild search index</Button>
        <Button variant="outline" onClick={() => job("run-due-sources")}>Collect due sources</Button>
      </div>
    </Card>
  );
  if (!canSystem) return <div>{f.node}{jobs}</div>;
  return (
    <div className="space-y-6">
      {f.node}
      <Loadable err={err} data={data}>{() => (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[["Schemes", data.schemes.total, `${data.schemes.demo} demo`], ["Users", data.users.total, Object.entries(data.users.by_role).map(([k, v]) => `${v} ${k}`).join(" · ")],
              ["Pending reviews", data.review_queue.pending || 0, `${data.review_queue.approved || 0} approved`],
              ["Ingestion success", pct(data.ingestion.success_rate), `${data.ingestion.runs} runs`],
              ["Search p50 / p95", `${data.search.p50_ms ?? "—"} / ${data.search.p95_ms ?? "—"} ms`, `${data.search.count} searches`],
              ["Zero-result searches", pct(data.search.zero_result_rate), "share of last 1000"],
              ["Reminders", data.notifications.reminders_scheduled, `${data.notifications.reminders_sent} sent`],
              ["Email delivery", pct(data.notifications.email_delivery_rate), Object.entries(data.notifications.emails).map(([k, v]) => `${v} ${k}`).join(" · ") || "none"]].map(([l, n, s]) => (
              <Card key={l as string} className="p-4"><p className="text-sm text-slate-500">{l}</p><p className="mt-1 text-2xl font-bold tabular-nums">{n}</p><p className="text-xs text-slate-500">{s}</p></Card>
            ))}
          </div>
          <Card className="flex flex-wrap items-center gap-2 p-4 text-sm">
            <span className="font-semibold">AI components:</span>
            <Badge tone={data.ai.llm_available ? "teal" : "amber"}>LLM {data.ai.llm_provider} · {data.ai.llm_model} · {data.ai.llm_available ? "available" : "unavailable (fallback active)"}</Badge>
            <Badge tone="navy">Embeddings: {data.ai.embedding_model}</Badge>
          </Card>
          <div className="grid gap-6 lg:grid-cols-2">
            <BarList title="Schemes by lifecycle" rows={toRows(data.schemes.by_lifecycle)} />
            <BarList title="Published schemes by application status" rows={toRows(data.schemes.by_application_status)} />
            <BarList title="Review queue by status" rows={toRows(data.review_queue)} />
            <BarList title="Ingestion runs by status" rows={toRows(data.ingestion.by_status)} />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <div><h3 className="mb-2 font-semibold">API latency (this process)</h3>
              <Table head={<><Th>Route group</Th><Th>Requests</Th><Th>p50 ms</Th><Th>p95 ms</Th><Th>5xx errors</Th></>}>
                {Object.entries(data.api_latency || {}).map(([k, v]: [string, any]) => <tr key={k}><Td>{k}</Td><Td>{v.count}</Td><Td>{v.p50_ms}</Td><Td>{v.p95_ms}</Td><Td>{v.errors_5xx ?? 0}</Td></tr>)}
              </Table></div>
            <div><h3 className="mb-2 font-semibold">Pilot feedback</h3>
              <Table head={<><Th>Question</Th><Th>Average (1–5)</Th><Th>Responses</Th></>}>
                {data.feedback.map((x: any) => <tr key={x.kind}><Td>{titleCase(x.kind)}</Td><Td>{x.avg_rating}</Td><Td>{x.count}</Td></tr>)}
                {!data.feedback.length && <tr><Td className="text-slate-500">No feedback collected yet.</Td></tr>}
              </Table></div>
          </div>
        </>
      )}</Loadable>
      {jobs}
    </div>
  );
}
