import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Button, Card, Chip, Field, Input, Select } from "@/components/ui";
import { JourneyViz } from "@/components/domain";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useVocab } from "@/lib/vocab";

const STEPS = ["Who are you?", "Your sector", "Your stage", "Your location", "Support you need"];

export default function Onboarding() {
  const v = useVocab();
  const { user, refresh } = useAuth();
  const nav = useNavigate();
  const [step, setStep] = useState(0);
  const [f, setF] = useState({
    applicant_type: "", sectors: [] as string[], stage: "", country: "India", state: "", district: "",
    institution_name: user?.institution?.name || "", support_needed: [] as string[], project_title: "",
  });
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const toggle = (k: "sectors" | "support_needed", code: string, max = 12) => {
    const cur = f[k];
    setF({ ...f, [k]: cur.includes(code) ? cur.filter((c) => c !== code) : cur.length >= max ? cur : [...cur, code] });
  };
  const valid = [!!f.applicant_type, f.sectors.length > 0, !!f.stage, !!f.country, true][step];
  const finish = async () => {
    setBusy(true); setErr(null);
    try {
      await api("/api/onboarding", { body: { ...f, state: f.state || null, district: f.district || null,
        institution_name: f.institution_name || null, project_title: f.project_title || null } });
      await refresh();
      nav("/dashboard");
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  if (!v) return <div className="page">Loading…</div>;
  return (
    <div className="page max-w-3xl">
      <p className="eyebrow">Getting started · step {step + 1} of 5</p>
      <h1 className="mt-1 text-3xl font-bold">{STEPS[step]}</h1>
      <div className="mt-3 flex gap-1" aria-hidden>{STEPS.map((_, i) => <div key={i} className={`h-1.5 flex-1 rounded ${i <= step ? "bg-teal-500" : "bg-slate-200"}`} />)}</div>
      <Card className="mt-6 p-6">
        {err && <div className="mb-4"><Alert tone="error">{err}</Alert></div>}
        {step === 0 && (
          <div className="grid gap-2 sm:grid-cols-2">
            {v.applicant_types.map((a) => (
              <button key={a.code} type="button" onClick={() => setF({ ...f, applicant_type: a.code })}
                className={`rounded-lg border p-3 text-left text-sm ${f.applicant_type === a.code ? "border-teal-500 bg-teal-50 font-semibold" : "border-slate-200 hover:border-teal-300"}`}>{a.label}</button>
            ))}
          </div>
        )}
        {step === 1 && (
          <>
            <p className="mb-3 text-sm text-slate-600">Choose up to five sectors your innovation belongs to.</p>
            <div className="flex flex-wrap gap-2">{v.sectors.map((s) => <Chip key={s.code} active={f.sectors.includes(s.code)} onClick={() => toggle("sectors", s.code, 5)}>{s.label}</Chip>)}</div>
            <div className="mt-5"><Field label="Project title (optional)" htmlFor="pt"><Input id="pt" value={f.project_title} onChange={(e) => setF({ ...f, project_title: e.target.value })} placeholder="e.g. Low-cost soil moisture sensor" /></Field></div>
          </>
        )}
        {step === 2 && (
          <>
            <p className="mb-3 text-sm text-slate-600">Where is your innovation today? Select a stage. TRL is optional – you can add it later.</p>
            <JourneyViz selected={f.stage} onSelect={(c) => setF({ ...f, stage: c })} />
          </>
        )}
        {step === 3 && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Country" htmlFor="country"><Input id="country" value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })} /></Field>
            <Field label="State / UT" htmlFor="state">
              <Select id="state" value={f.state} onChange={(e) => setF({ ...f, state: e.target.value })} disabled={f.country.trim().toLowerCase() !== "india"}>
                <option value="">Select…</option>{v.states.map((s) => <option key={s}>{s}</option>)}
              </Select>
            </Field>
            <Field label="District (optional)" htmlFor="district"><Input id="district" value={f.district} onChange={(e) => setF({ ...f, district: e.target.value })} /></Field>
            <Field label="Institution (optional)" htmlFor="inst"><Input id="inst" value={f.institution_name} onChange={(e) => setF({ ...f, institution_name: e.target.value })} /></Field>
          </div>
        )}
        {step === 4 && (
          <>
            <p className="mb-3 text-sm text-slate-600">What kind of support are you looking for? Choose any.</p>
            <div className="flex flex-wrap gap-2">{v.support_types.map((s) => <Chip key={s.code} active={f.support_needed.includes(s.code)} onClick={() => toggle("support_needed", s.code)}>{s.label}</Chip>)}</div>
            <p className="mt-5 text-xs text-slate-500">We only ask for more details later, when a specific scheme needs them. Your project details stay private.</p>
          </>
        )}
        <div className="mt-6 flex justify-between">
          <Button variant="ghost" onClick={() => setStep(step - 1)} disabled={step === 0}>Back</Button>
          {step < 4 ? <Button onClick={() => setStep(step + 1)} disabled={!valid}>Continue</Button>
            : <Button onClick={finish} loading={busy}>See my opportunities</Button>}
        </div>
      </Card>
    </div>
  );
}
