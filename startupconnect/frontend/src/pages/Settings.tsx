import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download } from "lucide-react";
import { Alert, Button, Card, CardBody, CardHeader, CardTitle, Checkbox, Field, Input } from "@/components/ui";
import { api, tokenStore } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const PREF_LABELS: Record<string, string> = {
  in_app: "In-app notifications", email: "Email notifications", deadline_reminders: "Deadline reminders",
  new_matches: "New matching opportunities", eligibility_changes: "Eligibility changes", funding_changes: "Funding amount changes",
  window_opening: "Application windows opening", saved_changes: "Changes to saved opportunities", missing_documents: "Missing-document reminders",
};
const OFFSETS = [60, 30, 15, 7, 3, 1, 0];

export default function Settings() {
  const { user, refresh, logout } = useAuth();
  const nav = useNavigate();
  const [prefs, setPrefs] = useState<any>(null);
  const [msg, setMsg] = useState<{ t: "success" | "error"; m: string } | null>(null);
  const [pw, setPw] = useState({ current_password: "", new_password: "" });
  const [del, setDel] = useState({ password: "", confirm: "" });
  useEffect(() => { api("/api/notification-preferences").then(setPrefs); }, []);
  const run = async (fn: () => Promise<unknown>, ok: string) => {
    setMsg(null);
    try { await fn(); setMsg({ t: "success", m: ok }); } catch (e) { setMsg({ t: "error", m: (e as Error).message }); }
  };
  const savePrefs = () => run(async () => setPrefs(await api("/api/notification-preferences", { method: "PUT", body: prefs })), "Notification preferences saved. Reminders were rescheduled.");
  const consent = (k: string, val: boolean) => run(async () => { await api("/api/privacy/consent", { method: "PUT", body: { [k]: val } }); await refresh(); }, "Consent updated.");
  const exportData = () => run(async () => {
    const data = await api("/api/privacy/export");
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const a = document.createElement("a"); a.href = url; a.download = "startupconnect-my-data.json"; a.click(); URL.revokeObjectURL(url);
  }, "Your data export has been downloaded.");
  const resend = () => run(() => api("/api/auth/resend-verification", { method: "POST" }), "Verification email sent (check the outbox in development).");

  return (
    <div className="page max-w-3xl space-y-6">
      <div><p className="eyebrow">Settings</p><h1 className="text-3xl font-bold">Account, notifications and privacy</h1></div>
      {msg && <Alert tone={msg.t} onClose={() => setMsg(null)}>{msg.m}</Alert>}

      <Card><CardHeader><CardTitle>Account</CardTitle></CardHeader>
        <CardBody className="space-y-1 text-sm">
          <p><strong>{user?.full_name}</strong> · {user?.email}</p>
          <p>Role: {user?.role}{user?.institution ? ` · ${user.institution.name}` : ""}</p>
          <p>Email {user?.email_verified ? "verified" : <>not verified · <button className="text-teal-700 underline" onClick={resend}>resend verification</button></>}</p>
        </CardBody></Card>

      {prefs && (
        <Card><CardHeader><CardTitle>Notification preferences</CardTitle></CardHeader>
          <CardBody className="space-y-4">
            <div className="grid gap-2 sm:grid-cols-2">{Object.keys(PREF_LABELS).map((k) => <Checkbox key={k} id={`p-${k}`} checked={!!prefs[k]} onChange={(c) => setPrefs({ ...prefs, [k]: c })} label={PREF_LABELS[k]} />)}</div>
            <div><p className="label">Remind me this many days before a deadline</p>
              <div className="flex flex-wrap gap-3">{OFFSETS.map((o) => (
                <Checkbox key={o} id={`o-${o}`} checked={prefs.deadline_offsets.includes(o)} label={o === 0 ? "On the day" : `${o} days`}
                  onChange={(c) => setPrefs({ ...prefs, deadline_offsets: c ? [...prefs.deadline_offsets, o] : prefs.deadline_offsets.filter((x: number) => x !== o) })} />
              ))}</div></div>
            <Button onClick={savePrefs}>Save preferences</Button>
          </CardBody></Card>
      )}

      <Card><CardHeader><CardTitle>Privacy and consent</CardTitle></CardHeader>
        <CardBody className="space-y-3 text-sm">
          <p className="text-slate-600">Your innovation descriptions are private by default. StartupConnect does not ask for Aadhaar, PAN, bank details or government portal logins.</p>
          <Checkbox id="c-llm" checked={!!user?.consent.external_llm} onChange={(c) => consent("external_llm", c)}
            label="Allow my project details to be sent to an external AI provider, if the administrator configures one. (The default local model runs on StartupConnect's own server and needs no consent.)" />
          <Checkbox id="c-inst" checked={!!user?.consent.institution_analytics} onChange={(c) => consent("institution_analytics", c)}
            label="Include my activity in my institution's anonymised, aggregated analytics." />
          <p className="text-xs text-slate-500">Privacy notice version {user?.consent.version || "—"}, accepted {user?.consent.privacy_at ? new Date(user.consent.privacy_at).toLocaleDateString() : "—"}.</p>
          <Button variant="outline" onClick={exportData}><Download className="h-4 w-4" />Download my data (JSON)</Button>
        </CardBody></Card>

      <Card><CardHeader><CardTitle>Change password</CardTitle></CardHeader>
        <CardBody>
          <form className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); run(async () => { const r = await api<{ access_token: string }>("/api/auth/change-password", { body: pw }); tokenStore.set(r.access_token); setPw({ current_password: "", new_password: "" }); }, "Password changed. Other signed-in sessions have been signed out."); }}>
            <Field label="Current password" htmlFor="cp"><Input id="cp" type="password" autoComplete="current-password" required value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} /></Field>
            <Field label="New password" htmlFor="np"><Input id="np" type="password" autoComplete="new-password" required value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></Field>
            <div><Button type="submit">Change password</Button></div>
          </form>
        </CardBody></Card>

      <Card className="border-red-200"><CardHeader><CardTitle className="text-red-700">Delete account</CardTitle></CardHeader>
        <CardBody>
          <p className="mb-3 text-sm text-slate-600">This permanently deletes your profile, projects, saved items, reminders, tracker entries and conversations. Audit records keep the action but not your identity.</p>
          <form className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); run(async () => { await api("/api/privacy/delete-account", { body: del }); logout(); nav("/"); }, "Account deleted."); }}>
            <Field label="Password" htmlFor="dp"><Input id="dp" type="password" required value={del.password} onChange={(e) => setDel({ ...del, password: e.target.value })} /></Field>
            <Field label='Type "DELETE" to confirm' htmlFor="dc"><Input id="dc" required value={del.confirm} onChange={(e) => setDel({ ...del, confirm: e.target.value })} /></Field>
            <div><Button type="submit" variant="danger" disabled={del.confirm !== "DELETE"}>Delete my account</Button></div>
          </form>
        </CardBody></Card>
    </div>
  );
}
