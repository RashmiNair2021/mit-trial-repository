import { useState } from "react";
import { Badge, Button, Card, Field, Select, Textarea } from "@/components/ui";
import { DemoBadge } from "@/components/domain";
import { api } from "@/lib/api";
import { fmtDate, titleCase } from "@/lib/format";
import { Json, Loadable, Table, Td, Th, useFlash, useLoad } from "./common";

function Detail({ id, onDone }: { id: number; onDone: (m: string) => void }) {
  const { data, err } = useLoad<any>(`/api/admin/verification/${id}`);
  const [payload, setPayload] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const f = useFlash();
  const decide = async (kind: "approve" | "reject" | "request-changes") => {
    let body: any = { notes: notes || null };
    if (kind === "approve" && payload !== null) {
      try { body.payload = JSON.parse(payload); } catch { f.setMsg({ t: "error", m: "Edited payload is not valid JSON" }); return; }
    }
    if (kind !== "approve" && !notes) { f.setMsg({ t: "error", m: "Please add a note explaining the decision." }); return; }
    const r = await f.run(() => api(`/api/admin/verification/${id}/${kind}`, { body }), "Done");
    if (r) onDone(kind === "approve" ? "Approved and published. Users who saved it were notified of changes." : kind === "reject" ? "Rejected." : "Sent back for changes.");
  };
  return (
    <Loadable err={err} data={data}>{() => (
      <div className="space-y-4 text-sm">
        {f.node}
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-lg font-semibold">#{data.id} · {data.scheme_name || "Untitled candidate"}</h3>
          <Badge tone="navy">{data.request_type}</Badge><Badge>{data.extraction_method}</Badge><Badge tone={data.status === "pending" ? "amber" : "slate"}>{data.status}</Badge>
          {data.is_demo && <DemoBadge />}
        </div>
        {data.warnings?.length > 0 && <ul className="rounded-lg bg-amberx-50 p-3 text-amberx-700">{data.warnings.map((w: string) => <li key={w}>⚠ {w}</li>)}</ul>}
        {data.duplicate_of_scheme_id && <p className="text-red-700">Possible duplicate of scheme #{data.duplicate_of_scheme_id}.</p>}
        {data.change_types?.length > 0 && <p>Change types: {data.change_types.map((c: string) => <Badge key={c} tone="amber">{c}</Badge>)}</p>}
        {data.diff && Object.keys(data.diff).length > 0 && (
          <div><p className="label">Changes (old → new)</p>
            <Table head={<><Th>Field</Th><Th>Current</Th><Th>Proposed</Th></>}>
              {Object.entries(data.diff).map(([k, d]: [string, any]) => <tr key={k}><Td className="font-mono text-xs">{k}</Td>
                <Td className="text-red-700">{JSON.stringify(d.old ?? null)?.slice(0, 300)}</Td><Td className="text-teal-700">{JSON.stringify(d.new ?? null)?.slice(0, 300)}</Td></tr>)}
            </Table></div>
        )}
        {Array.isArray(data.evidence) && data.evidence.length > 0 && (
          <div><p className="label">Source evidence for extracted values</p>
            <ul className="space-y-1">{data.evidence.map((e: any, i: number) => <li key={i}><span className="font-mono text-xs">{e.field}</span>: “{e.quote}”</li>)}</ul></div>
        )}
        <div className="grid gap-4 lg:grid-cols-2">
          <div><p className="label">Proposed record {payload === null && <button className="ml-2 text-teal-700 underline" onClick={() => setPayload(JSON.stringify(data.proposed, null, 2))}>Edit before approving</button>}</p>
            {payload === null ? <Json value={data.proposed} /> : <Textarea aria-label="Edited payload" rows={18} className="font-mono text-xs" value={payload} onChange={(e) => setPayload(e.target.value)} />}</div>
          {data.document && <div><p className="label">Source document: {data.document.title} {data.document.url && <a className="text-teal-700 underline" href={data.document.url} target="_blank" rel="noopener noreferrer">open</a>}</p>
            <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-xs">{data.document.text_excerpt}</pre></div>}
        </div>
        {data.status === "pending" || data.status === "needs_changes" ? (
          <Card className="space-y-3 p-4">
            <p className="text-xs text-slate-500">Check every value against the official source. AI-extracted data is never published without this approval.</p>
            <Field label="Review notes" htmlFor="rv-notes"><Textarea id="rv-notes" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => decide("approve")}>Approve and publish</Button>
              <Button variant="outline" onClick={() => decide("request-changes")}>Request changes</Button>
              <Button variant="danger" onClick={() => decide("reject")}>Reject</Button>
            </div>
          </Card>
        ) : <p className="text-slate-500">Reviewed {fmtDate(data.reviewed_at)}{data.review_notes ? ` – ${data.review_notes}` : ""}</p>}
      </div>
    )}</Loadable>
  );
}

export default function Review() {
  const [status, setStatus] = useState("pending");
  const list = useLoad<any[]>(`/api/admin/verification?status=${status}`);
  const [sel, setSel] = useState<number | null>(null);
  const f = useFlash();
  return (
    <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
      <div>
        <Select aria-label="Queue status" value={status} onChange={(e) => { setStatus(e.target.value); setSel(null); }} className="mb-3">
          {["pending", "needs_changes", "approved", "rejected", "all"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}
        </Select>
        <Loadable err={list.err} data={list.data}>{() => (
          <ul className="max-h-[70vh] divide-y divide-slate-100 overflow-y-auto rounded-xl border border-slate-200 bg-white">
            {list.data!.map((v) => (
              <li key={v.id}><button onClick={() => setSel(v.id)} className={`w-full px-3 py-2 text-left text-sm ${sel === v.id ? "bg-teal-50" : "hover:bg-slate-50"}`}>
                <p className="font-medium">#{v.id} {v.scheme_name || "Untitled candidate"}</p>
                <p className="text-xs text-slate-500">{v.request_type} · {v.extraction_method} · {fmtDate(v.created_at)}{v.warnings?.length ? ` · ${v.warnings.length} warning(s)` : ""}</p>
              </button></li>
            ))}
            {!list.data!.length && <li className="p-4 text-sm text-slate-500">Queue is empty.</li>}
          </ul>
        )}</Loadable>
      </div>
      <div>{f.node}{sel ? <Detail key={sel} id={sel} onDone={(m) => { f.setMsg({ t: "success", m }); setSel(null); list.reload(); }} /> : <p className="text-sm text-slate-500">Select a request to review.</p>}</div>
    </div>
  );
}
