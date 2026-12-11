import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Alert, Badge, Button, Card, CardBody, CardHeader, CardTitle, Checkbox, Chip, Field, Input, Select, Spinner, Textarea } from "@/components/ui";
import { JourneyViz } from "@/components/domain";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { labelOf, useVocab } from "@/lib/vocab";

type Project = Record<string, any> & { id: number; title: string; sectors: string[]; support_needed: string[]; available_documents: string[] };
type Profile = { applicant_type: string | null; country: string | null; state: string | null; district: string | null;
  institution_name: string | null; has_institutional_affiliation: boolean | null; age: number | null; extra_facts: Record<string, unknown> };

const TRI = [["", "Not answered"], ["true", "Yes"], ["false", "No"]];
const triVal = (v: unknown) => (v === true ? "true" : v === false ? "false" : "");
const fromTri = (s: string) => (s === "" ? null : s === "true");
const numOrNull = (s: string) => (s === "" ? null : Number(s));

export default function ProfilePage() {
  const v = useVocab();
  const { refresh } = useAuth();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [editId, setEditId] = useState<number | null>(null);
  const [draft, setDraft] = useState<Project | null>(null);
  const [msg, setMsg] = useState<{ t: "success" | "error"; m: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const r = await api<any>("/api/profile");
    setProfile(r.profile || { applicant_type: null, country: "India", state: null, district: null, institution_name: null, has_institutional_affiliation: null, age: null, extra_facts: {} });
    setProjects(r.projects); setActiveId(r.active_project_id);
    const id = editId ?? r.active_project_id ?? r.projects[0]?.id ?? null;
    setEditId(id); setDraft(r.projects.find((p: Project) => p.id === id) || null);
  };
  useEffect(() => { load().catch((e) => setMsg({ t: "error", m: e.message })); }, []); // eslint-disable-line

  const choose = (p: Project) => { setEditId(p.id); setDraft({ ...p }); };
  const saveProfile = async () => {
    if (!profile) return;
    setBusy(true);
    try {
      const { applicant_type, country, state, district, institution_name, has_institutional_affiliation, age } = profile;
      await api("/api/profile", { method: "PUT", body: { applicant_type, country, state: state || null, district, institution_name, has_institutional_affiliation, age } });
      setMsg({ t: "success", m: "Profile saved. Recommendations will update." });
    } catch (e) { setMsg({ t: "error", m: (e as Error).message }); } finally { setBusy(false); }
  };
  const saveProject = async () => {
    if (!draft) return;
    setBusy(true);
    try {
      const keys = ["title", "description", "problem_statement", "proposed_solution", "technology_used", "sectors", "stage_code", "trl",
        "support_needed", "funding_requirement_inr", "startup_registered", "dpiit_recognised", "incorporation_date", "team_size",
        "annual_revenue_inr", "previous_funding_inr", "previous_govt_grant", "patent_status", "has_customers", "exports_or_intl_customers", "available_documents"];
      const body: Record<string, unknown> = {};
      keys.forEach((k) => { body[k] = draft[k] === "" ? null : draft[k]; });
      await api(`/api/projects/${draft.id}`, { method: "PUT", body });
      setMsg({ t: "success", m: "Project saved." });
      await load();
    } catch (e) { setMsg({ t: "error", m: (e as Error).message }); } finally { setBusy(false); }
  };
  const addProject = async () => {
    try {
      const p = await api<Project>("/api/projects", { body: { title: "New innovation" } });
      await load(); choose(p);
    } catch (e) { setMsg({ t: "error", m: (e as Error).message }); }
  };
  const removeProject = async (p: Project) => {
    if (!confirm(`Delete project "${p.title}"? This cannot be undone.`)) return;
    await api(`/api/projects/${p.id}`, { method: "DELETE" });
    setEditId(null); await load(); await refresh();
  };
  const activate = async (p: Project) => { await api(`/api/projects/${p.id}/activate`, { method: "POST" }); setActiveId(p.id); await refresh(); };

  if (!v || !profile) return <div className="page"><Spinner /></div>;
  const set = (k: string, val: unknown) => draft && setDraft({ ...draft, [k]: val });
  const toggleIn = (k: string, code: string) => draft && set(k, (draft[k] || []).includes(code) ? draft[k].filter((c: string) => c !== code) : [...(draft[k] || []), code]);

  return (
    <div className="page space-y-6">
      <div>
        <p className="eyebrow">Innovation profile</p>
        <h1 className="text-3xl font-bold">Your profile and projects</h1>
        <p className="mt-1 text-sm text-slate-600">Only fill what you know. Unknown answers lead to “More information needed”, never to a wrong “Not eligible”. Project details are private by default.</p>
      </div>
      {msg && <Alert tone={msg.t} onClose={() => setMsg(null)}>{msg.m}</Alert>}

      <Card>
        <CardHeader><CardTitle>About you</CardTitle></CardHeader>
        <CardBody className="grid gap-4 md:grid-cols-3">
          <Field label="Applicant type" htmlFor="at">
            <Select id="at" value={profile.applicant_type || ""} onChange={(e) => setProfile({ ...profile, applicant_type: e.target.value || null })}>
              <option value="">Not set</option>{v.applicant_types.map((a) => <option key={a.code} value={a.code}>{a.label}</option>)}
            </Select>
          </Field>
          <Field label="Country" htmlFor="pc"><Input id="pc" value={profile.country || ""} onChange={(e) => setProfile({ ...profile, country: e.target.value })} /></Field>
          <Field label="State / UT" htmlFor="ps">
            <Select id="ps" value={profile.state || ""} onChange={(e) => setProfile({ ...profile, state: e.target.value || null })}>
              <option value="">Not set</option>{v.states.map((s) => <option key={s}>{s}</option>)}
            </Select>
          </Field>
          <Field label="District" htmlFor="pd"><Input id="pd" value={profile.district || ""} onChange={(e) => setProfile({ ...profile, district: e.target.value })} /></Field>
          <Field label="Institution" htmlFor="pi"><Input id="pi" value={profile.institution_name || ""} onChange={(e) => setProfile({ ...profile, institution_name: e.target.value })} /></Field>
          <Field label="Age (only if a scheme asks)" htmlFor="pa"><Input id="pa" type="number" min={10} max={100} value={profile.age ?? ""} onChange={(e) => setProfile({ ...profile, age: numOrNull(e.target.value) })} /></Field>
          <Field label="Affiliated with an institution?" htmlFor="paf">
            <Select id="paf" value={triVal(profile.has_institutional_affiliation)} onChange={(e) => setProfile({ ...profile, has_institutional_affiliation: fromTri(e.target.value) })}>
              {TRI.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </Select>
          </Field>
          {Object.keys(profile.extra_facts || {}).length > 0 && (
            <div className="md:col-span-2 text-sm"><p className="label">Other answers you gave</p>
              <div className="flex flex-wrap gap-1">{Object.entries(profile.extra_facts).map(([k, val]) => <Badge key={k} tone="slate">{v.facts.find((f) => f.code === k)?.label || k}: {String(val)}</Badge>)}</div>
            </div>
          )}
          <div className="md:col-span-3"><Button onClick={saveProfile} loading={busy}>Save profile</Button></div>
        </CardBody>
      </Card>

      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        <Card>
          <CardHeader className="flex items-center justify-between"><CardTitle>Projects</CardTitle>
            <Button size="sm" variant="outline" onClick={addProject}><Plus className="h-4 w-4" />New</Button></CardHeader>
          <ul className="divide-y divide-slate-100">
            {projects.map((p) => (
              <li key={p.id} className={`flex items-center justify-between gap-2 px-4 py-3 ${editId === p.id ? "bg-teal-50" : ""}`}>
                <button className="min-w-0 text-left" onClick={() => choose(p)}>
                  <p className="truncate text-sm font-semibold">{p.title}</p>
                  <p className="text-xs text-slate-500">{labelOf(v.stages, p.stage_code) || "Stage not set"}</p>
                </button>
                {activeId === p.id ? <Badge tone="teal">Active</Badge> : <Button size="sm" variant="ghost" onClick={() => activate(p)}>Use</Button>}
              </li>
            ))}
            {!projects.length && <li className="p-4 text-sm text-slate-500">No projects yet.</li>}
          </ul>
        </Card>

        {draft ? (
          <Card>
            <CardHeader className="flex items-center justify-between"><CardTitle>Edit project</CardTitle>
              <Button size="sm" variant="danger" onClick={() => removeProject(draft)}><Trash2 className="h-4 w-4" />Delete</Button></CardHeader>
            <CardBody className="space-y-5">
              <Field label="Title" htmlFor="t"><Input id="t" value={draft.title || ""} onChange={(e) => set("title", e.target.value)} /></Field>
              <div className="grid gap-4 md:grid-cols-2">
                <Field label="Problem statement" htmlFor="pr"><Textarea id="pr" rows={3} value={draft.problem_statement || ""} onChange={(e) => set("problem_statement", e.target.value)} /></Field>
                <Field label="Proposed solution" htmlFor="so"><Textarea id="so" rows={3} value={draft.proposed_solution || ""} onChange={(e) => set("proposed_solution", e.target.value)} /></Field>
                <Field label="Description" htmlFor="de"><Textarea id="de" rows={3} value={draft.description || ""} onChange={(e) => set("description", e.target.value)} /></Field>
                <Field label="Technology used" htmlFor="te"><Textarea id="te" rows={3} value={draft.technology_used || ""} onChange={(e) => set("technology_used", e.target.value)} /></Field>
              </div>
              <div><p className="label">Sectors</p><div className="flex flex-wrap gap-2">{v.sectors.map((s) => <Chip key={s.code} active={draft.sectors.includes(s.code)} onClick={() => toggleIn("sectors", s.code)}>{s.label}</Chip>)}</div></div>
              <div><p className="label">Stage</p><JourneyViz selected={draft.stage_code} onSelect={(c) => set("stage_code", c)} /></div>
              <div className="grid gap-4 md:grid-cols-3">
                <Field label="TRL (1–9, blank if unknown)" htmlFor="trl">
                  <Select id="trl" value={draft.trl ?? ""} onChange={(e) => set("trl", numOrNull(e.target.value))}>
                    <option value="">Unknown</option>{[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => <option key={n} value={n}>TRL {n}</option>)}
                  </Select>
                </Field>
                <Field label="Funding requirement (INR)" htmlFor="fr"><Input id="fr" type="number" min={0} value={draft.funding_requirement_inr ?? ""} onChange={(e) => set("funding_requirement_inr", numOrNull(e.target.value))} /></Field>
                <Field label="Team size" htmlFor="ts"><Input id="ts" type="number" min={1} value={draft.team_size ?? ""} onChange={(e) => set("team_size", numOrNull(e.target.value))} /></Field>
                {([["startup_registered", "Registered legal entity?"], ["dpiit_recognised", "DPIIT recognised?"], ["previous_govt_grant", "Previous government grant?"],
                  ["has_customers", "Paying customers?"], ["exports_or_intl_customers", "International customers / exports?"]] as const).map(([k, l]) => (
                  <Field key={k} label={l} htmlFor={k}><Select id={k} value={triVal(draft[k])} onChange={(e) => set(k, fromTri(e.target.value))}>{TRI.map(([a, b]) => <option key={a} value={a}>{b}</option>)}</Select></Field>
                ))}
                <Field label="Patent status" htmlFor="pat">
                  <Select id="pat" value={draft.patent_status || ""} onChange={(e) => set("patent_status", e.target.value || null)}>
                    <option value="">Not answered</option>{["none", "idea", "filed", "granted"].map((s) => <option key={s} value={s}>{s}</option>)}
                  </Select>
                </Field>
                <Field label="Incorporation date" htmlFor="inc"><Input id="inc" type="date" value={draft.incorporation_date || ""} onChange={(e) => set("incorporation_date", e.target.value || null)} /></Field>
                <Field label="Annual revenue (INR)" htmlFor="rev"><Input id="rev" type="number" min={0} value={draft.annual_revenue_inr ?? ""} onChange={(e) => set("annual_revenue_inr", numOrNull(e.target.value))} /></Field>
                <Field label="Funding received so far (INR)" htmlFor="pf"><Input id="pf" type="number" min={0} value={draft.previous_funding_inr ?? ""} onChange={(e) => set("previous_funding_inr", numOrNull(e.target.value))} /></Field>
              </div>
              <div><p className="label">Support needed</p><div className="flex flex-wrap gap-2">{v.support_types.map((s) => <Chip key={s.code} active={draft.support_needed.includes(s.code)} onClick={() => toggleIn("support_needed", s.code)}>{s.label}</Chip>)}</div></div>
              <div>
                <p className="label">Documents you already have</p>
                <p className="mb-2 text-xs text-slate-500">Tick what is ready. We use this to list missing documents – we never ask you to upload identity or bank documents.</p>
                <div className="grid gap-1 sm:grid-cols-2">{v.documents.map((d) => <Checkbox key={d.code} id={`doc-${d.code}`} checked={draft.available_documents.includes(d.code)} onChange={() => toggleIn("available_documents", d.code)} label={d.label} />)}</div>
              </div>
              <Button onClick={saveProject} loading={busy}>Save project</Button>
            </CardBody>
          </Card>
        ) : <Card className="p-6 text-sm text-slate-500">Create a project to describe your innovation.</Card>}
      </div>
    </div>
  );
}
