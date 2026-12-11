import { Link } from "react-router-dom";
import { Badge, Button } from "@/components/ui";
import { DemoBadge } from "@/components/domain";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { Loadable, Table, Td, Th, useFlash, useLoad } from "./common";

export function Changes() {
  const { data, err } = useLoad<any>("/api/admin/changes");
  return (
    <Loadable err={err} data={data}>{() => (
      <div className="space-y-6">
        <div><h3 className="mb-2 font-semibold">Detected changes to existing schemes</h3>
          <Table head={<><Th>Request</Th><Th>Scheme</Th><Th>Change types</Th><Th>Status</Th><Th>Detected</Th></>}>
            {data.requests.map((v: any) => <tr key={v.id}><Td>#{v.id}</Td><Td>{v.scheme_name} {v.is_demo && <DemoBadge />}</Td>
              <Td>{(v.change_types || []).map((c: string) => <Badge key={c} tone="amber">{c}</Badge>)}</Td><Td>{v.status}</Td><Td>{fmtDate(v.created_at)}</Td></tr>)}
            {!data.requests.length && <tr><Td className="text-slate-500">None.</Td></tr>}
          </Table></div>
        <div><h3 className="mb-2 font-semibold">Source pages whose content changed</h3>
          <Table head={<><Th>Log</Th><Th>URL</Th><Th>Status</Th><Th>Message</Th><Th>When</Th></>}>
            {data.source_changes.map((l: any) => <tr key={l.id}><Td>#{l.id}</Td><Td className="break-all">{l.url}</Td><Td>{l.status}</Td><Td>{l.message}</Td><Td>{fmtDate(l.at)}</Td></tr>)}
            {!data.source_changes.length && <tr><Td className="text-slate-500">None.</Td></tr>}
          </Table></div>
      </div>
    )}</Loadable>
  );
}

export function Expired({ canVerify }: { canVerify: boolean }) {
  const list = useLoad<any[]>("/api/admin/expired");
  const f = useFlash();
  const act = (id: number, a: string) => f.run(() => api(`/api/admin/schemes/${id}/${a}`, { method: "POST" }), `${a} done.`).then(list.reload);
  return (
    <div>{f.node}
      <Loadable err={list.err} data={list.data}>{() => (
        <Table head={<><Th>Scheme</Th><Th>Reasons</Th><Th>Deadline</Th><Th>Last verified</Th><Th>Lifecycle</Th><Th>Actions</Th></>}>
          {list.data!.map((s) => <tr key={s.id}><Td><Link to={`/schemes/${s.id}`} className="hover:text-teal-700">{s.name}</Link> {s.is_demo && <DemoBadge />}</Td>
            <Td>{s.reasons.map((r: string) => <Badge key={r} tone="amber">{r}</Badge>)}</Td><Td>{fmtDate(s.closes_at)}</Td><Td>{fmtDate(s.last_verified_at)}</Td><Td>{s.lifecycle_status}</Td>
            <Td>{canVerify && <div className="flex gap-1">
              <Button size="sm" variant="outline" onClick={() => act(s.id, "reverify")}>Re-verify</Button>
              {s.lifecycle_status === "published" && <Button size="sm" variant="ghost" onClick={() => act(s.id, "archive")}>Archive</Button>}
              {s.lifecycle_status === "archived" && <Button size="sm" variant="ghost" onClick={() => act(s.id, "retire")}>Retire</Button>}
            </div>}</Td></tr>)}
          {!list.data!.length && <tr><Td className="text-slate-500">Nothing is stale or expired.</Td></tr>}
        </Table>
      )}</Loadable>
    </div>
  );
}

export function Logs() {
  const { data, err } = useLoad<any[]>("/api/admin/ingestion-logs");
  return (
    <Loadable err={err} data={data}>{() => (
      <Table head={<><Th>Run</Th><Th>URL</Th><Th>Status</Th><Th>HTTP</Th><Th>Changed</Th><Th>Items</Th><Th>Message</Th><Th>Started</Th></>}>
        {data!.map((l) => <tr key={l.id}><Td className="font-mono text-xs">{l.run_id?.slice(0, 8)}</Td><Td className="break-all text-xs">{l.url}</Td>
          <Td><Badge tone={["success", "unchanged"].includes(l.status) ? "teal" : l.status === "blocked" ? "amber" : "red"}>{l.status}</Badge></Td>
          <Td>{l.http_status ?? "—"}</Td><Td>{l.changed ? "yes" : "no"}</Td><Td>{l.items_found ?? "—"}</Td><Td className="text-xs">{l.message}</Td><Td>{fmtDate(l.started_at)}</Td></tr>)}
        {!data!.length && <tr><Td className="text-slate-500">No collection runs yet.</Td></tr>}
      </Table>
    )}</Loadable>
  );
}

export function Outbox() {
  const { data, err } = useLoad<any[]>("/api/admin/outbox");
  return (
    <Loadable err={err} data={data}>{() => (
      <div className="space-y-2">
        <p className="text-sm text-slate-600">All outgoing email is recorded here. Without SMTP settings, messages are logged (status “logged”) instead of sent – useful for development and the pilot.</p>
        <Table head={<><Th>To</Th><Th>Subject</Th><Th>Status</Th><Th>Created</Th></>}>
          {data!.map((e) => <tr key={e.id}><Td>{e.to}</Td><Td><details><summary className="cursor-pointer">{e.subject}</summary><pre className="mt-1 whitespace-pre-wrap text-xs text-slate-600">{e.body}</pre></details></Td>
            <Td>{e.status}{e.error && <p className="text-xs text-red-600">{e.error}</p>}</Td><Td>{fmtDate(e.created_at)}</Td></tr>)}
        </Table>
      </div>
    )}</Loadable>
  );
}
