import { useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { Badge, Button, Checkbox, Field, Input, Modal, Select, Textarea } from "@/components/ui";
import { DemoBadge } from "@/components/domain";
import { api, qs } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { useVocab } from "@/lib/vocab";
import { Loadable, Table, Td, Th, useFlash, useLoad } from "./common";

const JSON_FIELDS = ["rules", "required_documents", "application_procedure", "exclusion_criteria", "contact", "eligible_countries"] as const;
const TEXT_FIELDS = ["name", "summary", "official_url", "application_url", "currency", "funding_notes"] as const;

function toForm(s: any | null) {
  const f: Record<string, string> = {};
  const base = s || { geographic_scope: "national", currency: "INR", deadline_type: "unknown", country: "India" };
  [...TEXT_FIELDS, "description", "eligibility_text", "geographic_scope", "funding_type", "deadline_type", "opens_at", "closes_at", "funding_min", "funding_max", "trl_min", "trl_max", "organisation_id", "country"]
    .forEach((k) => { f[k] = base[k] ?? (k === "organisation_id" ? base.organisation?.id ?? "" : ""); });
  ["sectors", "stages", "categories", "applicant_types", "support_types", "eligible_states"].forEach((k) => { f[k] = (base[k] || []).join(","); });
  JSON_FIELDS.forEach((k) => {
    let v = base[k];
    if (k === "rules" && v) v = v.map((r: any) => ({ rule_key: r.rule_key, label: r.label, mandatory: r.mandatory, kind: r.kind, expression: r.expression, evidence_id: r.evidence_id }));
    f[k] = v == null ? "" : JSON.stringify(v, null, 2);
  });
  return f;
}

function fromForm(f: Record<string, string>) {
  const out: Record<string, unknown> = {};
  const str = (k: string) => (f[k] === "" ? null : f[k]);
  [...TEXT_FIELDS, "description", "eligibility_text", "geographic_scope", "funding_type", "deadline_type", "opens_at", "closes_at", "country"].forEach((k) => { out[k] = str(k); });
  ["funding_min", "funding_max", "trl_min", "trl_max", "organisation_id"].forEach((k) => { out[k] = f[k] === "" ? null : Number(f[k]); });
  ["sectors", "stages", "categories", "applicant_types", "support_types", "eligible_states"].forEach((k) => { out[k] = f[k].split(",").map((x) => x.trim()).filter(Boolean); });
  JSON_FIELDS.forEach((k) => {
    if (f[k].trim() === "") { if (k !== "rules") out[k] = null; return; }
    try { out[k] = JSON.parse(f[k]); } catch { throw new Error(`“${k}” is not valid JSON`); }
  });
  if (!out.name) throw new Error("Name is required");
  return out;
}

export function SchemeEditor({ scheme, onClose, onSaved }: { scheme: any | null; onClose: () => void; onSaved: (m: string) => void }) {
  const v = useVocab();
  const orgs = useLoad<any[]>("/api/admin/organisations");
  const [f, setF] = useState(() => toForm(scheme));
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: string, val: string) => setF({ ...f, [k]: val });
  const save = async () => {
    setBusy(true); setErr(null);
    try {
      const body = fromForm(f);
      if (scheme) {
        const r = await api<any>(`/api/admin/schemes/${scheme.id}`, { method: "PUT", body });
        onSaved(r.verification_request_id ? `Changes queued for review (request #${r.verification_request_id}).` : "Draft saved.");
      } else { const r = await api<any>("/api/admin/schemes", { body }); onSaved(`Draft ${r.scheme_code} created. Submit it for review to publish.`); }
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const inp = (k: string, label: string, type = "text") => <Field label={label} htmlFor={`se-${k}`}><Input id={`se-${k}`} type={type} value={f[k]} onChange={(e) => set(k, e.target.value)} /></Field>;
  const sel = (k: string, label: string, opts: { code: string; label: string }[]) => <Field label={label} htmlFor={`se-${k}`}><Select id={`se-${k}`} value={f[k]} onChange={(e) => set(k, e.target.value)}><option value="">—</option>{opts.map((o) => <option key={o.code} value={o.code}>{o.label}</option>)}</Select></Field>;
  const codes = (k: string, label: string, opts?: { code: string }[]) => <Field label={label} htmlFor={`se-${k}`} hint={opts ? `Comma-separated codes: ${opts.map((o) => o.code).join(", ")}` : "Comma-separated"}><Input id={`se-${k}`} value={f[k]} onChange={(e) => set(k, e.target.value)} /></Field>;
  return (
    <Modal open onClose={onClose} title={scheme ? `Edit ${scheme.scheme_code}` : "New scheme (manual entry)"} wide>
      <div className="max-h-[70vh] space-y-4 overflow-y-auto pr-1 text-sm">
        {scheme && scheme.lifecycle_status !== "draft" && <p className="rounded bg-amberx-50 p-2 text-xs text-amberx-700">This scheme is published. Saving creates a verification request; nothing changes publicly until a reviewer approves it.</p>}
        <p className="text-xs text-slate-500">Enter only what the official source states. Leave unknown values empty – never estimate amounts, dates or criteria.</p>
        {err && <p className="rounded bg-red-50 p-2 text-red-700">{err}</p>}
        <div className="grid gap-3 md:grid-cols-2">
          {inp("name", "Name")}
          <Field label="Organisation" htmlFor="se-org"><Select id="se-org" value={f.organisation_id} onChange={(e) => set("organisation_id", e.target.value)}><option value="">—</option>{orgs.data?.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</Select></Field>
          {inp("official_url", "Official URL")}{inp("application_url", "Application URL")}
          {sel("geographic_scope", "Scope", [{ code: "national", label: "National" }, { code: "state", label: "State" }, { code: "international", label: "International" }])}
          {sel("funding_type", "Funding type", v?.funding_types || [])}
          {inp("funding_min", "Funding min", "number")}{inp("funding_max", "Funding max", "number")}{inp("currency", "Currency (ISO)")}{inp("country", "Country")}
          {sel("deadline_type", "Deadline type", [{ code: "fixed", label: "Fixed" }, { code: "rolling", label: "Rolling" }, { code: "unknown", label: "Unknown" }])}
          <div className="grid grid-cols-2 gap-2">{inp("opens_at", "Opens", "date")}{inp("closes_at", "Closes", "date")}</div>
          {inp("trl_min", "TRL min", "number")}{inp("trl_max", "TRL max", "number")}
          {codes("sectors", "Sectors", v?.sectors)}{codes("stages", "Stages", v?.stages)}{codes("applicant_types", "Applicant types", v?.applicant_types)}
          {codes("support_types", "Support types", v?.support_types)}{codes("categories", "Categories", v?.categories)}{codes("eligible_states", "Eligible states (names)")}
        </div>
        <Field label="Summary" htmlFor="se-sum"><Textarea id="se-sum" rows={2} value={f.summary} onChange={(e) => set("summary", e.target.value)} /></Field>
        <Field label="Description" htmlFor="se-desc"><Textarea id="se-desc" rows={3} value={f.description} onChange={(e) => set("description", e.target.value)} /></Field>
        <Field label="Eligibility text (as stated)" htmlFor="se-el"><Textarea id="se-el" rows={3} value={f.eligibility_text} onChange={(e) => set("eligibility_text", e.target.value)} /></Field>
        <Field label="Funding notes" htmlFor="se-fn"><Input id="se-fn" value={f.funding_notes} onChange={(e) => set("funding_notes", e.target.value)} /></Field>
        {JSON_FIELDS.map((k) => (
          <Field key={k} label={`${k} (JSON)`} htmlFor={`se-${k}`} hint={k === "rules" ? 'List of {rule_key, label, mandatory, kind, expression, evidence_quote?, evidence_url?}. Test rules in the Rule tester tab.' : undefined}>
            <Textarea id={`se-${k}`} rows={k === "rules" ? 8 : 3} className="font-mono text-xs" value={f[k]} onChange={(e) => set(k, e.target.value)} />
          </Field>
        ))}
      </div>
      <div className="mt-4 flex justify-end gap-2"><Button variant="ghost" onClick={onClose}>Cancel</Button><Button onClick={save} loading={busy}>Save</Button></div>
    </Modal>
  );
}

export default function Schemes({ canVerify }: { canVerify: boolean }) {
  const [q, setQ] = useState("");
  const [lifecycle, setLifecycle] = useState("");
  const [demo, setDemo] = useState(true);
  const list = useLoad<any[]>(`/api/admin/schemes${qs({ q, lifecycle, include_demo: demo })}`);
  const [editing, setEditing] = useState<any | "new" | null>(null);
  const f = useFlash();
  const openEdit = async (id: number) => setEditing(await api(`/api/admin/schemes/${id}`));
  const action = (id: number, a: string) => f.run(() => api(`/api/admin/schemes/${id}/${a}`, { method: "POST" }), `Action “${a}” done.`).then(list.reload);
  const submit = (id: number) => f.run(() => api(`/api/admin/schemes/${id}/submit`, { method: "POST" }), (r) => `Submitted for review (request #${r.verification_request_id}).`).then(list.reload);
  return (
    <div>
      {f.node}
      <div className="mb-3 flex flex-wrap items-end gap-2">
        <Input aria-label="Search schemes" placeholder="Search name or code" value={q} onChange={(e) => setQ(e.target.value)} className="w-64" />
        <Select aria-label="Lifecycle" value={lifecycle} onChange={(e) => setLifecycle(e.target.value)} className="w-44">
          <option value="">All lifecycles</option>{["draft", "pending_review", "published", "archived", "retired"].map((x) => <option key={x}>{x}</option>)}
        </Select>
        <Checkbox id="incl-demo" checked={demo} onChange={setDemo} label="Include demo data" />
        <div className="flex-1" />
        <Button onClick={() => setEditing("new")}><Plus className="h-4 w-4" />New scheme</Button>
      </div>
      <Loadable err={list.err} data={list.data}>{() => (
        <Table head={<><Th>Code</Th><Th>Name</Th><Th>Lifecycle</Th><Th>Verification</Th><Th>Rules</Th><Th>Deadline</Th><Th>Verified</Th><Th>Actions</Th></>}>
          {list.data!.map((s) => (
            <tr key={s.id}>
              <Td className="font-mono text-xs">{s.scheme_code}</Td>
              <Td><Link to={`/schemes/${s.id}`} className="font-medium hover:text-teal-700">{s.name}</Link> {s.is_demo && <DemoBadge />}
                {s.conflicts.length > 0 && <p className="text-xs text-red-600">⚠ {s.conflicts.join("; ")}</p>}
                {s.pending_requests > 0 && <p className="text-xs text-amberx-700">{s.pending_requests} pending request(s)</p>}</Td>
              <Td><Badge tone={s.lifecycle_status === "published" ? "teal" : s.lifecycle_status === "draft" ? "slate" : "amber"}>{s.lifecycle_status}</Badge></Td>
              <Td>{s.verification_status}</Td><Td>{s.rule_count}</Td><Td>{fmtDate(s.closes_at)}</Td><Td>{fmtDate(s.last_verified_at)}</Td>
              <Td><div className="flex flex-wrap gap-1">
                <Button size="sm" variant="outline" onClick={() => openEdit(s.id)}>Edit</Button>
                {s.lifecycle_status === "draft" && <Button size="sm" onClick={() => submit(s.id)}>Submit</Button>}
                {canVerify && s.lifecycle_status === "published" && <>
                  <Button size="sm" variant="ghost" onClick={() => action(s.id, "reverify")}>Re-verify</Button>
                  <Button size="sm" variant="ghost" onClick={() => action(s.id, "archive")}>Archive</Button>
                  <Button size="sm" variant="ghost" onClick={() => confirm("Retire this scheme? It will be closed and hidden.") && action(s.id, "retire")}>Retire</Button></>}
                {canVerify && s.lifecycle_status === "archived" && <Button size="sm" variant="ghost" onClick={() => action(s.id, "restore")}>Restore</Button>}
              </div></Td>
            </tr>
          ))}
        </Table>
      )}</Loadable>
      {editing && <SchemeEditor scheme={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSaved={(m) => { setEditing(null); f.setMsg({ t: "success", m }); list.reload(); }} />}
    </div>
  );
}
