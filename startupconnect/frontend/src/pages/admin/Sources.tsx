import { useState } from "react";
import { Plus } from "lucide-react";
import { Badge, Button, Checkbox, Field, Input, Modal, Select, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { Loadable, Table, Td, Th, useFlash, useLoad } from "./common";

const EMPTY = { name: "", url: "", organisation_id: "", source_type: "html", level: "national", crawl_frequency_hours: 168, active: false, verification_status: "unverified", terms_notes: "", notes: "" };

export default function Sources() {
  const list = useLoad<any[]>("/api/admin/sources");
  const orgs = useLoad<any[]>("/api/admin/organisations");
  const [edit, setEdit] = useState<any>(null);
  const f = useFlash();
  const save = async () => {
    const body = { ...edit, organisation_id: edit.organisation_id ? Number(edit.organisation_id) : null, crawl_frequency_hours: Number(edit.crawl_frequency_hours), terms_notes: edit.terms_notes || null, notes: edit.notes || null };
    delete body.id;
    ["organisation", "robots_allowed", "last_checked_at", "last_status", "is_demo"].forEach((k) => delete body[k]);
    const r = await f.run(() => edit.id ? api(`/api/admin/sources/${edit.id}`, { method: "PUT", body }) : api("/api/admin/sources", { body }), "Source saved.");
    if (r) { setEdit(null); list.reload(); }
  };
  const robots = (id: number) => f.run(() => api(`/api/admin/sources/${id}/check-robots`, { method: "POST" }), (r) => `robots.txt allows collection: ${r.robots_allowed ? "yes" : "no"}. ${r.robots_allowed ? "" : r.note}`).then(list.reload);
  const run = (id: number) => f.run(() => api(`/api/admin/sources/${id}/run`, { method: "POST" }), (r) => `Run ${r.run_id || ""}: ${r.status}${r.message ? ` – ${r.message}` : ""}${r.verification_request_id ? ` → review request #${r.verification_request_id}` : ""}`).then(list.reload);
  return (
    <div>
      {f.node}
      <div className="mb-3 flex items-center justify-between">
        <p className="text-sm text-slate-600">Only verified, active sources are collected automatically. Collection respects robots.txt and stops on login walls, CAPTCHAs or rate-limit responses. Use manual upload otherwise.</p>
        <Button onClick={() => setEdit({ ...EMPTY })}><Plus className="h-4 w-4" />Add source</Button>
      </div>
      <Loadable err={list.err} data={list.data}>{() => (
        <Table head={<><Th>Source</Th><Th>Type</Th><Th>Verification</Th><Th>Active</Th><Th>robots.txt</Th><Th>Last check</Th><Th>Actions</Th></>}>
          {list.data!.map((s) => (
            <tr key={s.id}>
              <Td><p className="font-medium">{s.name}</p><a className="break-all text-xs text-teal-700 underline" href={s.url} target="_blank" rel="noopener noreferrer">{s.url}</a>{s.organisation && <p className="text-xs text-slate-500">{s.organisation}</p>}</Td>
              <Td>{s.source_type} · {s.level}</Td>
              <Td><Badge tone={s.verification_status === "verified" ? "teal" : "amber"}>{s.verification_status}</Badge></Td>
              <Td>{s.active ? "Yes" : "No"}</Td>
              <Td>{s.robots_allowed == null ? "unchecked" : s.robots_allowed ? "allowed" : "blocked/unreadable"}</Td>
              <Td>{fmtDate(s.last_checked_at)}<p className="text-xs text-slate-500">{s.last_status}</p></Td>
              <Td><div className="flex flex-wrap gap-1">
                <Button size="sm" variant="outline" onClick={() => setEdit({ ...EMPTY, ...s, organisation_id: s.organisation_id ?? "", terms_notes: s.terms_notes || "", notes: s.notes || "" })}>Edit</Button>
                <Button size="sm" variant="ghost" onClick={() => robots(s.id)}>Check robots</Button>
                <Button size="sm" variant="ghost" disabled={s.verification_status !== "verified"} onClick={() => run(s.id)}>Run now</Button>
              </div></Td>
            </tr>
          ))}
        </Table>
      )}</Loadable>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Edit source" : "Add source"} wide>
        {edit && <div className="grid gap-3 text-sm md:grid-cols-2">
          <Field label="Name" htmlFor="s-name"><Input id="s-name" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
          <Field label="Official URL" htmlFor="s-url"><Input id="s-url" value={edit.url} onChange={(e) => setEdit({ ...edit, url: e.target.value })} /></Field>
          <Field label="Organisation" htmlFor="s-org"><Select id="s-org" value={edit.organisation_id} onChange={(e) => setEdit({ ...edit, organisation_id: e.target.value })}><option value="">—</option>{orgs.data?.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</Select></Field>
          <Field label="Type" htmlFor="s-type"><Select id="s-type" value={edit.source_type} onChange={(e) => setEdit({ ...edit, source_type: e.target.value })}>{["html", "pdf", "rss", "api", "manual"].map((x) => <option key={x}>{x}</option>)}</Select></Field>
          <Field label="Level" htmlFor="s-level"><Select id="s-level" value={edit.level} onChange={(e) => setEdit({ ...edit, level: e.target.value })}>{["national", "state", "international"].map((x) => <option key={x}>{x}</option>)}</Select></Field>
          <Field label="Check every (hours)" htmlFor="s-freq"><Input id="s-freq" type="number" min={1} value={edit.crawl_frequency_hours} onChange={(e) => setEdit({ ...edit, crawl_frequency_hours: e.target.value })} /></Field>
          <Field label="Verification" htmlFor="s-ver"><Select id="s-ver" value={edit.verification_status} onChange={(e) => setEdit({ ...edit, verification_status: e.target.value })}>{["unverified", "verified", "rejected"].map((x) => <option key={x}>{x}</option>)}</Select></Field>
          <div className="pt-6"><Checkbox id="s-active" checked={edit.active} onChange={(c) => setEdit({ ...edit, active: c })} label="Active (automated collection)" /></div>
          <Field label="Terms of use notes" htmlFor="s-terms"><Textarea id="s-terms" rows={2} value={edit.terms_notes} onChange={(e) => setEdit({ ...edit, terms_notes: e.target.value })} /></Field>
          <Field label="Notes" htmlFor="s-notes"><Textarea id="s-notes" rows={2} value={edit.notes} onChange={(e) => setEdit({ ...edit, notes: e.target.value })} /></Field>
          <div className="md:col-span-2 flex justify-end gap-2"><Button variant="ghost" onClick={() => setEdit(null)}>Cancel</Button><Button onClick={save}>Save</Button></div>
        </div>}
      </Modal>
    </div>
  );
}
