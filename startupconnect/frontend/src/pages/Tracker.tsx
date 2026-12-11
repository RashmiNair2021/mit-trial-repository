import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Trash2 } from "lucide-react";
import { Alert, Badge, Button, Card, Empty, Field, Input, Modal, Select, Spinner, Textarea } from "@/components/ui";
import { DemoBadge } from "@/components/domain";
import { api } from "@/lib/api";
import { deadlineText, fmtDate, money, titleCase } from "@/lib/format";
import { useVocab } from "@/lib/vocab";

export default function Tracker() {
  const v = useVocab();
  const [items, setItems] = useState<any[] | null>(null);
  const [saved, setSaved] = useState<any[]>([]);
  const [edit, setEdit] = useState<any>(null);
  const [addId, setAddId] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [view, setView] = useState<"board" | "list">("board");
  const load = () => Promise.all([api<any[]>("/api/applications"), api<any[]>("/api/saved")]).then(([a, s]) => { setItems(a); setSaved(s); }).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);
  const statuses = v?.tracker_statuses || [];
  const move = async (id: number, status: string) => { await api(`/api/applications/${id}`, { method: "PATCH", body: { status } }); load(); };
  const add = async () => { try { await api("/api/applications", { body: { scheme_id: Number(addId), status: "interested" } }); setAddId(""); load(); } catch (e) { setErr((e as Error).message); } };
  const saveEdit = async () => {
    try {
      await api(`/api/applications/${edit.id}`, { method: "PATCH", body: { status: edit.status, notes: edit.notes || null, applied_on: edit.applied_on || null,
        reported_outcome_amount: edit.reported_outcome_amount === "" || edit.reported_outcome_amount == null ? null : Number(edit.reported_outcome_amount) } });
      setEdit(null); load();
    } catch (e) { setErr((e as Error).message); }
  };
  const remove = async (id: number) => { if (confirm("Stop tracking this application?")) { await api(`/api/applications/${id}`, { method: "DELETE" }); setEdit(null); load(); } };
  if (!items) return <div className="page"><Spinner /></div>;
  const tracked = new Set(items.map((i) => i.scheme?.id));
  const untracked = saved.filter((s) => !tracked.has(s.scheme.id));

  return (
    <div className="page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><p className="eyebrow">Application tracker</p><h1 className="text-3xl font-bold">Track your applications</h1>
          <p className="mt-1 text-sm text-slate-600">Statuses are entered by you. StartupConnect does not receive updates from funding agencies.</p></div>
        <div className="flex gap-2">
          {untracked.length > 0 && <>
            <Select aria-label="Saved opportunity to track" value={addId} onChange={(e) => setAddId(e.target.value)} className="w-64">
              <option value="">Track a saved opportunity…</option>{untracked.map((s) => <option key={s.scheme.id} value={s.scheme.id}>{s.scheme.name}</option>)}
            </Select>
            <Button onClick={add} disabled={!addId}>Add</Button></>}
          <Button variant="outline" onClick={() => setView(view === "board" ? "list" : "board")}>{view === "board" ? "List view" : "Board view"}</Button>
        </div>
      </div>
      {err && <div className="mt-3"><Alert tone="error" onClose={() => setErr(null)}>{err}</Alert></div>}
      {!items.length ? <div className="mt-6"><Empty title="No applications tracked yet">Open an opportunity and choose a status under “Track your application”, or add a saved opportunity above.</Empty></div> :
        view === "board" ? (
          <div className="mt-6 flex gap-3 overflow-x-auto pb-3">
            {statuses.map((st) => {
              const col = items.filter((i) => i.status === st);
              return (
                <div key={st} className="w-64 shrink-0 rounded-xl bg-slate-100 p-2"
                  onDragOver={(e) => e.preventDefault()} onDrop={(e) => { const id = Number(e.dataTransfer.getData("text/plain")); if (id) move(id, st); }}>
                  <p className="flex justify-between px-1 pb-2 text-xs font-semibold uppercase tracking-wide text-slate-600">{titleCase(st)}<span>{col.length}</span></p>
                  <div className="space-y-2">{col.map((i) => (
                    <div key={i.id} draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", String(i.id))} className="cursor-grab rounded-lg bg-white p-3 text-sm shadow-sm">
                      <Link to={`/schemes/${i.scheme?.id}`} className="font-semibold hover:text-teal-700">{i.scheme?.name}</Link>
                      <p className="mt-0.5 text-xs text-slate-500">{i.scheme && deadlineText(i.scheme)}</p>
                      {i.scheme?.is_demo && <DemoBadge />}
                      <div className="mt-2 flex items-center justify-between gap-1">
                        <Select aria-label={`Status for ${i.scheme?.name}`} className="h-8 text-xs" value={i.status} onChange={(e) => move(i.id, e.target.value)}>
                          {statuses.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}
                        </Select>
                        <Button size="sm" variant="ghost" onClick={() => setEdit({ ...i })}>Edit</Button>
                      </div>
                    </div>
                  ))}</div>
                </div>
              );
            })}
          </div>
        ) : (
          <Card className="mt-6 overflow-x-auto">
            <table className="w-full text-sm"><thead><tr className="bg-slate-50 text-left"><th className="p-3">Opportunity</th><th className="p-3">Status</th><th className="p-3">Applied on</th><th className="p-3">Outcome</th><th className="p-3">Updated</th><th className="p-3"><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>{items.map((i) => <tr key={i.id} className="border-t border-slate-100">
                <td className="p-3"><Link to={`/schemes/${i.scheme?.id}`} className="font-medium hover:text-teal-700">{i.scheme?.name}</Link></td>
                <td className="p-3"><Badge tone="navy">{titleCase(i.status)}</Badge></td><td className="p-3">{fmtDate(i.applied_on)}</td>
                <td className="p-3">{i.reported_outcome_amount ? money(i.reported_outcome_amount) : "—"}</td><td className="p-3">{fmtDate(i.updated_at)}</td>
                <td className="p-3"><Button size="sm" variant="ghost" onClick={() => setEdit({ ...i })}>Edit</Button></td></tr>)}</tbody></table>
          </Card>
        )}
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.scheme?.name || "Edit"}>
        {edit && <div className="space-y-3 text-sm">
          <Field label="Status" htmlFor="es"><Select id="es" value={edit.status} onChange={(e) => setEdit({ ...edit, status: e.target.value })}>{statuses.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select></Field>
          <Field label="Applied on" htmlFor="ea"><Input id="ea" type="date" value={edit.applied_on || ""} onChange={(e) => setEdit({ ...edit, applied_on: e.target.value })} /></Field>
          <Field label="Amount awarded (if any, INR)" htmlFor="eo"><Input id="eo" type="number" min={0} value={edit.reported_outcome_amount ?? ""} onChange={(e) => setEdit({ ...edit, reported_outcome_amount: e.target.value })} /></Field>
          <Field label="Notes" htmlFor="en"><Textarea id="en" rows={3} maxLength={2000} value={edit.notes || ""} onChange={(e) => setEdit({ ...edit, notes: e.target.value })} /></Field>
          {edit.history?.length > 0 && <div><p className="label">History</p><ul className="text-xs text-slate-600">{edit.history.map((h: any, k: number) => <li key={k}>{fmtDate(h.at)} – {titleCase(h.status || "")}</li>)}</ul></div>}
          <p className="text-xs text-slate-500">{edit.source_note}</p>
          <div className="flex justify-between"><Button variant="danger" onClick={() => remove(edit.id)}><Trash2 className="h-4 w-4" />Remove</Button><Button onClick={saveEdit}>Save</Button></div>
        </div>}
      </Modal>
    </div>
  );
}
