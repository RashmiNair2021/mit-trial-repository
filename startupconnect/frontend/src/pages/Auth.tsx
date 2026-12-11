import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Alert, Button, Card, Checkbox, Field, Input, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useVocab } from "@/lib/vocab";

function Shell({ title, children, sub }: { title: string; sub?: string; children: ReactNode }) {
  return (
    <div className="page flex justify-center py-12">
      <Card className="w-full max-w-md p-6">
        <h1 className="text-2xl font-bold">{title}</h1>
        {sub && <p className="mt-1 text-sm text-slate-600">{sub}</p>}
        <div className="mt-6">{children}</div>
      </Card>
    </div>
  );
}

export function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null);
    try {
      const u = await login(email, password);
      const next = sp.get("next");
      nav(next && next.startsWith("/") ? next : u.onboarding_completed || u.role !== "user" ? "/dashboard" : "/onboarding");
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <Shell title="Log in" sub="Welcome back to StartupConnect.">
      <form onSubmit={submit} className="space-y-4">
        {err && <Alert tone="error">{err}</Alert>}
        <Field label="Email" htmlFor="email"><Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password" htmlFor="password"><Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <Button type="submit" className="w-full" loading={busy}>Log in</Button>
        <div className="flex justify-between text-sm">
          <Link to="/forgot-password" className="text-teal-700 hover:underline">Forgot password?</Link>
          <Link to="/register" className="text-teal-700 hover:underline">Create an account</Link>
        </div>
      </form>
      <details className="mt-6 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
        <summary className="cursor-pointer font-semibold">Demo accounts (synthetic data)</summary>
        <p className="mt-2">Password for all: <code>Demo@StartupConnect1</code></p>
        <ul className="mt-1 space-y-0.5">
          {["ananya.demo", "meera.demo", "arjun.demo"].map((p) => <li key={p}><button type="button" className="text-teal-700 underline" onClick={() => { setEmail(`${p}@startupconnect.example`); setPassword("Demo@StartupConnect1"); }}>{p}@startupconnect.example</button></li>)}
          {["admin", "reviewer", "incubation"].map((p) => <li key={p}><button type="button" className="text-teal-700 underline" onClick={() => { setEmail(`${p}@startupconnect.example`); setPassword("Demo@StartupConnect1"); }}>{p}@startupconnect.example</button></li>)}
        </ul>
      </details>
    </Shell>
  );
}

export function Register() {
  const { register } = useAuth();
  const v = useVocab();
  const nav = useNavigate();
  const [f, setF] = useState({ full_name: "", email: "", password: "", applicant_type: "student", institution_id: "", institution_name: "" });
  const [consent, setConsent] = useState(false);
  const [instConsent, setInstConsent] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: string, val: string) => setF({ ...f, [k]: val });
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setErr(null);
    if (!consent) { setErr("Please accept the privacy notice to continue."); return; }
    setBusy(true);
    try {
      await register({ full_name: f.full_name, email: f.email, password: f.password, applicant_type: f.applicant_type,
        institution_id: f.institution_id ? Number(f.institution_id) : null, institution_name: f.institution_name || null,
        privacy_consent: consent, institution_analytics_consent: instConsent });
      nav("/onboarding");
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <Shell title="Create your account" sub="It takes a minute. You can add details later, only when a scheme needs them.">
      <form onSubmit={submit} className="space-y-4">
        {err && <Alert tone="error">{err}</Alert>}
        <Field label="Full name" htmlFor="name"><Input id="name" required value={f.full_name} onChange={(e) => set("full_name", e.target.value)} /></Field>
        <Field label="Email" htmlFor="remail"><Input id="remail" type="email" required autoComplete="email" value={f.email} onChange={(e) => set("email", e.target.value)} /></Field>
        <Field label="Password" htmlFor="rpw" hint="At least 10 characters, mixing three of: lowercase, uppercase, digits, symbols.">
          <Input id="rpw" type="password" required autoComplete="new-password" value={f.password} onChange={(e) => set("password", e.target.value)} />
        </Field>
        <Field label="I am a…" htmlFor="role">
          <Select id="role" value={f.applicant_type} onChange={(e) => set("applicant_type", e.target.value)}>
            {v?.applicant_types.map((a) => <option key={a.code} value={a.code}>{a.label}</option>)}
          </Select>
        </Field>
        <Field label="Institution (optional)" htmlFor="inst">
          <Select id="inst" value={f.institution_id} onChange={(e) => set("institution_id", e.target.value)}>
            <option value="">Not listed / none</option>
            {v?.institutions.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
          </Select>
        </Field>
        {!f.institution_id && <Field label="Institution name (if not listed)" htmlFor="instn"><Input id="instn" value={f.institution_name} onChange={(e) => set("institution_name", e.target.value)} /></Field>}
        <div className="space-y-2 rounded-lg bg-slate-50 p-3">
          <Checkbox id="consent" checked={consent} onChange={setConsent} label={<>I have read the privacy notice. My innovation details stay <strong>private by default</strong> and are used only to suggest opportunities. I can export or delete my data at any time.</>} />
          {f.institution_id && <Checkbox id="iconsent" checked={instConsent} onChange={setInstConsent} label="My institution may include my (anonymised, aggregated) activity in its innovation analytics." />}
        </div>
        <p className="text-xs text-slate-500">We never ask for Aadhaar, PAN, bank details or government portal passwords.</p>
        <Button type="submit" className="w-full" loading={busy}>Create account</Button>
        <p className="text-center text-sm">Already registered? <Link to="/login" className="text-teal-700 hover:underline">Log in</Link></p>
      </form>
    </Shell>
  );
}

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <Shell title="Reset your password" sub="We'll email you a link that is valid for one hour.">
      <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); setBusy(true); try { setMsg((await api<any>("/api/auth/forgot-password", { body: { email } })).message); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } }}>
        {msg && <Alert tone="success">{msg}</Alert>}
        <Field label="Email" htmlFor="femail"><Input id="femail" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Button type="submit" className="w-full" loading={busy}>Send reset link</Button>
      </form>
    </Shell>
  );
}

export function ResetPassword() {
  const [sp] = useSearchParams();
  const [pw, setPw] = useState("");
  const [msg, setMsg] = useState<{ t: "success" | "error"; m: string } | null>(null);
  return (
    <Shell title="Choose a new password">
      <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); try { setMsg({ t: "success", m: (await api<any>("/api/auth/reset-password", { body: { token: sp.get("token"), password: pw } })).message }); } catch (e) { setMsg({ t: "error", m: (e as Error).message }); } }}>
        {msg && <Alert tone={msg.t}>{msg.m} {msg.t === "success" && <Link to="/login" className="underline">Log in</Link>}</Alert>}
        <Field label="New password" htmlFor="npw"><Input id="npw" type="password" required value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
        <Button type="submit" className="w-full">Update password</Button>
      </form>
    </Shell>
  );
}

export function VerifyEmail() {
  const [sp] = useSearchParams();
  const [msg, setMsg] = useState<{ t: "success" | "error"; m: string } | null>(null);
  useEffect(() => {
    api<any>("/api/auth/verify-email", { body: { token: sp.get("token") } })
      .then((r) => setMsg({ t: "success", m: r.message })).catch((e) => setMsg({ t: "error", m: e.message }));
  }, [sp]);
  return <Shell title="Email verification">{msg ? <Alert tone={msg.t}>{msg.m}</Alert> : <p>Verifying…</p>}</Shell>;
}
