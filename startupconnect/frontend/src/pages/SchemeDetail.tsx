import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Bell, Bookmark, BookmarkCheck, CalendarPlus, ClipboardList, ExternalLink, History, MessageSquare } from "lucide-react";
import { Alert, Badge, Button, Card, CardBody, CardHeader, CardTitle, Field, Input, Modal, Select, Spinner } from "@/components/ui";
import { CompareToggle, DemoBanner, Disclaimer, EligibilityPanel, OfficialLink, titleScope } from "@/components/domain";
import { api, download } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { deadlineText, fmtDate, money, titleCase } from "@/lib/format";
import { labelOf, useVocab } from "@/lib/vocab";

export default function SchemeDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const v = useVocab();
  const [s, setS] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [checklist, setChecklist] = useState<any>(null);
  const [versions, setVersions] = useState<any[] | null>(null);
  const [remOpen, setRemOpen] = useState(false);
  const [remDate, setRemDate] = useState("");
  const [remNote, setRemNote] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => api(`/api/schemes/${id}`).then(setS).catch((e) => setErr(e.message)), [id]);
  useEffect(() => { setS(null); setChecklist(null); setVersions(null); load(); }, [load]);

  const act = async (fn: () => Promise<unknown>, ok: string) => {
    setBusy(true); setMsg(null);
    try { await fn(); setMsg(ok); await load(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  if (err && !s) return <div className="page"><Alert tone="error">{err}</Alert></div>;
  if (!s) return <div className="page"><Spinner /></div>;

  const toggleSave = () => act(() => s.saved ? api(`/api/saved/${s.id}`, { method: "DELETE" }) : api("/api/saved", { body: { scheme_id: s.id } }),
    s.saved ? "Removed from saved." : "Saved. Deadline reminders were scheduled where dates are confirmed.");
  const track = (status: string) => act(() => s.tracking ? api("/api/applications").then((list: any[]) => {
    const t = list.find((x) => x.scheme?.id === s.id); return api(`/api/applications/${t.id}`, { method: "PATCH", body: { status } });
  }) : api("/api/applications", { body: { scheme_id: s.id, status } }), "Tracker updated.");
  const addReminder = () => act(async () => {
    await api("/api/reminders", { body: remDate ? { scheme_id: s.id, remind_on: remDate, note: remNote || null } : { scheme_id: s.id } });
    setRemOpen(false); setRemDate(""); setRemNote("");
  }, "Reminder set.");
  const answer = async (facts: Record<string, unknown>) => { await api("/api/profile/facts", { body: { facts } }); await load(); setChecklist(null); };

  return (
    <div className="page space-y-6">
      <Link to="/explore" className="text-sm text-teal-700">← Back to explore</Link>
      {msg && <Alert tone="success" onClose={() => setMsg(null)}>{msg}</Alert>}
      {err && <Alert tone="error" onClose={() => setErr(null)}>{err}</Alert>}
      <Card className="overflow-hidden">
        {s.is_demo && <DemoBanner />}
        <div className="p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0">
              <p className="text-sm text-slate-500">{s.organisation?.name} · {titleScope(s.geographic_scope)}{s.eligible_states?.length ? ` · ${s.eligible_states.join(", ")}` : ""}</p>
              <h1 className="mt-1 text-2xl font-bold sm:text-3xl">{s.name}</h1>
              <p className="mt-2 max-w-3xl text-slate-600">{s.summary}</p>
              <div className="mt-3 flex flex-wrap gap-1">
                {s.sectors.map((x: string) => <Badge key={x} tone="navy">{labelOf(v?.sectors, x)}</Badge>)}
                {s.stages.map((x: string) => <Badge key={x} tone="teal">{labelOf(v?.stages, x)}</Badge>)}
                {s.trl_min && <Badge>TRL {s.trl_min}–{s.trl_max ?? 9}</Badge>}
              </div>
            </div>
            <div className="flex flex-col items-stretch gap-2 sm:w-60">
              <OfficialLink url={s.application_url || s.official_url} demo={s.is_demo} />
              {user && <Button variant="outline" onClick={toggleSave} loading={busy}>{s.saved ? <><BookmarkCheck className="h-4 w-4" />Saved</> : <><Bookmark className="h-4 w-4" />Save</>}</Button>}
              {user && <Button variant="outline" onClick={() => setRemOpen(true)}><Bell className="h-4 w-4" />Set reminder</Button>}
              {(s.closes_at || s.opens_at) && <Button variant="ghost" onClick={() => download(`/api/schemes/${s.id}/ics`, `${s.scheme_code}.ics`)}><CalendarPlus className="h-4 w-4" />Add to calendar (.ics)</Button>}
              <div className="flex justify-center"><CompareToggle id={s.id} /></div>
            </div>
          </div>
          <dl className="mt-6 grid gap-4 border-t border-slate-100 pt-4 text-sm sm:grid-cols-4">
            <div><dt className="label">Funding</dt><dd className="font-semibold">{s.funding_max ? `${s.funding_min ? money(s.funding_min, s.currency) + " – " : "Up to "}${money(s.funding_max, s.currency)}` : "Not stated"}</dd>
              <dd className="text-xs text-slate-500">{labelOf(v?.funding_types, s.funding_type)}</dd></div>
            <div><dt className="label">Deadline</dt><dd className="font-semibold">{deadlineText(s)}</dd><dd className="text-xs text-slate-500">{titleCase(s.deadline_type || "unknown")}{s.opens_at ? ` · opens ${fmtDate(s.opens_at)}` : ""}</dd></div>
            <div><dt className="label">Who can apply</dt><dd>{(s.applicant_types || []).map((a: string) => labelOf(v?.applicant_types, a)).join(", ") || "See guidelines"}</dd></div>
            <div><dt className="label">Last verified</dt><dd>{fmtDate(s.last_verified_at)}</dd>
              <dd><button className="text-xs text-teal-700 underline" onClick={() => api(`/api/schemes/${s.id}/versions`).then(setVersions)}><History className="mr-0.5 inline h-3 w-3" />{s.version_count} version(s)</button></dd></div>
          </dl>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          {s.description && <Card><CardHeader><CardTitle>About this opportunity</CardTitle></CardHeader><CardBody className="whitespace-pre-line text-sm text-slate-700">{s.description}</CardBody></Card>}
          {s.funding_notes && <Card><CardHeader><CardTitle>Funding details</CardTitle></CardHeader><CardBody className="text-sm">{s.funding_notes}</CardBody></Card>}
          <Card><CardHeader><CardTitle>Eligibility (from official guidelines)</CardTitle></CardHeader>
            <CardBody className="space-y-3 text-sm">
              {s.eligibility_text && <p className="whitespace-pre-line text-slate-700">{s.eligibility_text}</p>}
              {s.exclusion_criteria?.length > 0 && <div><p className="label">Not eligible if</p><ul className="list-disc pl-5">{s.exclusion_criteria.map((x: string) => <li key={x}>{x}</li>)}</ul></div>}
            </CardBody></Card>
          <Card><CardHeader><CardTitle>Required documents</CardTitle></CardHeader>
            <CardBody><ul className="space-y-1 text-sm">{(s.required_documents || []).map((d: any) => {
              const missing = s.eligibility?.missing_documents?.some((m: any) => m.code === d.code);
              return <li key={d.code || d.name} className="flex items-center gap-2"><span className={missing ? "text-amberx-700" : user ? "text-teal-700" : ""}>{user ? (missing ? "○" : "✓") : "•"}</span>{d.name}{!d.mandatory && <span className="text-xs text-slate-500">(optional)</span>}</li>;
            })}{!s.required_documents?.length && <li className="text-slate-500">Not stated in the source.</li>}</ul></CardBody></Card>
          {s.application_procedure?.length > 0 && <Card><CardHeader><CardTitle>How to apply</CardTitle></CardHeader>
            <CardBody><ol className="list-decimal space-y-1 pl-5 text-sm">{s.application_procedure.map((x: string) => <li key={x}>{x}</li>)}</ol>
              <p className="mt-3 text-xs text-slate-500">Applications are submitted only on the official portal. StartupConnect never asks for your portal login.</p></CardBody></Card>}
          {s.documents?.length > 0 && <Card><CardHeader><CardTitle>Source documents</CardTitle></CardHeader>
            <CardBody><ul className="space-y-1 text-sm">{s.documents.map((d: any) => <li key={d.id} className="flex items-center gap-2">{d.url ? <a href={d.url} target="_blank" rel="noopener noreferrer" className="text-teal-700 underline">{d.title}</a> : d.title}<span className="text-xs text-slate-500">{d.doc_type} · fetched {fmtDate(d.fetched_at)}</span></li>)}</ul></CardBody></Card>}
          {s.contact && <p className="text-sm text-slate-600">Contact: {Object.entries(s.contact).filter(([k]) => k !== "note").map(([k, val]) => `${k}: ${val}`).join(" · ")}</p>}
        </div>

        <div className="space-y-6">
          <Card><CardBody>
            {user ? <EligibilityPanel a={s.eligibility} onAnswer={answer} /> : (
              <div className="text-sm"><p className="font-semibold">Check your eligibility</p><p className="mt-1 text-slate-600">Log in to see which criteria you meet, what is missing and what to do next.</p>
                <Link to={`/login?next=/schemes/${s.id}`}><Button className="mt-3 w-full">Log in to check</Button></Link></div>
            )}
          </CardBody></Card>
          {user && (
            <Card>
              <CardHeader><CardTitle>Track your application</CardTitle></CardHeader>
              <CardBody className="space-y-2 text-sm">
                <Select aria-label="Application status" value={s.tracking || ""} onChange={(e) => e.target.value && track(e.target.value)}>
                  <option value="">Not tracking</option>{v?.tracker_statuses.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}
                </Select>
                <p className="text-xs text-slate-500">Self-reported. Funding agencies do not send status updates to StartupConnect.</p>
              </CardBody>
            </Card>
          )}
          {user && (
            <Card>
              <CardHeader className="flex items-center justify-between"><CardTitle><ClipboardList className="mr-1 inline h-4 w-4" />Preparation checklist</CardTitle>
                {!checklist && <Button size="sm" variant="outline" onClick={() => api(`/api/schemes/${s.id}/checklist`).then(setChecklist)}>Generate</Button>}</CardHeader>
              {checklist && <CardBody><ul className="space-y-1 text-sm">{checklist.items.map((it: any, i: number) => (
                <li key={i} className="flex gap-2"><input type="checkbox" defaultChecked={it.done} className="mt-1 accent-teal-600" aria-label={it.text} /><span className={it.done ? "text-slate-400 line-through" : ""}>{it.text}</span></li>
              ))}</ul></CardBody>}
            </Card>
          )}
          {s.reminders?.length > 0 && (
            <Card><CardHeader><CardTitle>Your reminders</CardTitle></CardHeader>
              <ul className="divide-y divide-slate-100 text-sm">{s.reminders.map((r: any) => (
                <li key={r.id} className="flex items-center justify-between px-5 py-2"><span>{fmtDate(r.remind_on)}{r.offset_days != null ? ` (${r.offset_days} day${r.offset_days === 1 ? "" : "s"} before)` : ""}{r.note ? ` – ${r.note}` : ""}</span>
                  <button className="text-xs text-red-600" onClick={() => act(() => api(`/api/reminders/${r.id}`, { method: "DELETE" }), "Reminder cancelled.")}>Cancel</button></li>
              ))}</ul></Card>
          )}
          <Link to={`/assistant?scheme=${s.id}&q=${encodeURIComponent(`What documents do I need for ${s.name}?`)}`} className="flex items-center gap-2 text-sm font-semibold text-teal-700"><MessageSquare className="h-4 w-4" />Ask StartupConnect AI about this</Link>
          <a href={s.official_url || "#"} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 text-xs text-slate-500"><ExternalLink className="h-3 w-3" />Official source: {s.official_url}</a>
          <Disclaimer />
        </div>
      </div>

      <Modal open={remOpen} onClose={() => setRemOpen(false)} title="Set a reminder">
        <div className="space-y-3 text-sm">
          {s.closes_at && <p>Leave the date empty to schedule the standard reminders (your preferred days before the {fmtDate(s.closes_at)} deadline).</p>}
          <Field label="Custom reminder date" htmlFor="rd"><Input id="rd" type="date" min={new Date().toISOString().slice(0, 10)} value={remDate} onChange={(e) => setRemDate(e.target.value)} /></Field>
          <Field label="Note (optional)" htmlFor="rn"><Input id="rn" value={remNote} maxLength={300} onChange={(e) => setRemNote(e.target.value)} /></Field>
          <Button onClick={addReminder} loading={busy} disabled={!remDate && !s.closes_at && !s.opens_at}>Save reminder</Button>
        </div>
      </Modal>
      <Modal open={!!versions} onClose={() => setVersions(null)} title="Version history">
        <ul className="space-y-2 text-sm">{versions?.map((x) => <li key={x.id}><strong>v{x.version_no}</strong> · {fmtDate(x.created_at)}<p className="text-slate-600">{x.change_summary || "Initial publication"}</p></li>)}</ul>
      </Modal>
    </div>
  );
}
