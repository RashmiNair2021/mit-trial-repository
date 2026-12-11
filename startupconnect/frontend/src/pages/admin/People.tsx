import { useState } from "react";
import { Button, Checkbox, Input, Select } from "@/components/ui";
import { DemoBadge } from "@/components/domain";
import { api, qs } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { useVocab } from "@/lib/vocab";
import { Loadable, Table, Td, Th, useFlash, useLoad } from "./common";

export function Users() {
  const [q, setQ] = useState("");
  const list = useLoad<any[]>(`/api/admin/users${qs({ q })}`);
  const v = useVocab();
  const f = useFlash();
  const patch = (id: number, body: any) => f.run(() => api(`/api/admin/users/${id}`, { method: "PATCH", body }), "User updated.").then(list.reload);
  return (
    <div>{f.node}
      <Input aria-label="Search users" placeholder="Search email or name" className="mb-3 w-72" value={q} onChange={(e) => setQ(e.target.value)} />
      <Loadable err={list.err} data={list.data}>{() => (
        <Table head={<><Th>User</Th><Th>Role</Th><Th>Institution</Th><Th>Active</Th><Th>Verified</Th><Th>Last login</Th></>}>
          {list.data!.map((u) => <tr key={u.id}>
            <Td><p className="font-medium">{u.full_name} {u.is_demo && <DemoBadge />}</p><p className="text-xs text-slate-500">{u.email}</p></Td>
            <Td><Select aria-label={`Role for ${u.email}`} className="h-8 w-40 text-xs" value={u.role} onChange={(e) => patch(u.id, { role: e.target.value })}>{["user", "institution_admin", "reviewer", "admin"].map((r) => <option key={r}>{r}</option>)}</Select></Td>
            <Td><Select aria-label={`Institution for ${u.email}`} className="h-8 w-48 text-xs" value={v?.institutions.find((i) => i.name === u.institution)?.id ?? 0} onChange={(e) => patch(u.id, { institution_id: Number(e.target.value) })}>
              <option value={0}>None</option>{v?.institutions.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</Select></Td>
            <Td><Checkbox id={`act-${u.id}`} checked={u.is_active} onChange={(c) => patch(u.id, { is_active: c })} label={u.is_active ? "Active" : "Disabled"} /></Td>
            <Td>{u.email_verified ? "Yes" : "No"}</Td><Td>{fmtDate(u.last_login_at)}</Td></tr>)}
        </Table>
      )}</Loadable>
    </div>
  );
}

export function Audit() {
  const [action, setAction] = useState("");
  const list = useLoad<any[]>(`/api/admin/audit${qs({ action })}`);
  return (
    <div>
      <Input aria-label="Filter by action prefix" placeholder="Action prefix, e.g. scheme. or privacy." className="mb-3 w-72" value={action} onChange={(e) => setAction(e.target.value)} />
      <Loadable err={list.err} data={list.data}>{() => (
        <Table head={<><Th>When</Th><Th>Actor</Th><Th>Action</Th><Th>Entity</Th><Th>Details</Th><Th>IP</Th></>}>
          {list.data!.map((a) => <tr key={a.id}><Td className="whitespace-nowrap">{new Date(a.at).toLocaleString()}</Td><Td>{a.actor || "system / deleted"}</Td><Td className="font-mono text-xs">{a.action}</Td>
            <Td>{a.entity_type} {a.entity_id}</Td><Td className="max-w-md break-all font-mono text-[11px] text-slate-600">{a.details && JSON.stringify(a.details).slice(0, 240)}</Td><Td>{a.ip}</Td></tr>)}
        </Table>
      )}</Loadable>
    </div>
  );
}

export function Weights() {
  const { data, err, reload } = useLoad<any>("/api/admin/settings/weights");
  const [w, setW] = useState<Record<string, number> | null>(null);
  const f = useFlash();
  const cur = w || (data ? Object.fromEntries(Object.entries(data.weights).map(([k, v]) => [k, Math.round((v as number) * 100)])) : null);
  const total = cur ? Object.values(cur).reduce((a, b) => a + Number(b), 0) : 0;
  const save = () => f.run(() => api("/api/admin/settings/weights", { method: "PUT", body: cur }), "Weights saved and normalised.").then(() => { setW(null); reload(); });
  return (
    <Loadable err={err} data={data}>{() => (
      <div className="max-w-xl space-y-3 text-sm">{f.node}
        <p className="text-slate-600">Ranking weights apply after eligibility gating (not-eligible opportunities are never ranked above eligible ones). {data.note}</p>
        {cur && Object.keys(cur).map((k) => (
          <label key={k} className="grid grid-cols-[180px_1fr_48px] items-center gap-3">
            <span>{data.labels[k] || k}</span>
            <input type="range" min={0} max={100} value={cur[k]} onChange={(e) => setW({ ...cur, [k]: Number(e.target.value) })} className="accent-teal-600" />
            <span className="text-right tabular-nums">{total ? Math.round((cur[k] / total) * 100) : 0}%</span>
          </label>
        ))}
        <div className="flex gap-2"><Button onClick={save} disabled={!total}>Save weights</Button>
          <Button variant="ghost" onClick={() => setW(Object.fromEntries(Object.entries(data.defaults).map(([k, v]) => [k, Math.round((v as number) * 100)])))}>Reset to defaults</Button></div>
      </div>
    )}</Loadable>
  );
}
