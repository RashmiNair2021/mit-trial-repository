import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Bot, Plus, Send, Trash2, User as UserIcon } from "lucide-react";
import { Alert, Badge, Button, Card, Spinner, Textarea } from "@/components/ui";
import { DemoBadge, Disclaimer, EligibilityBadge, FollowUpQuestions } from "@/components/domain";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

type Msg = { id: number; role: string; content: string; citations: any[]; meta: any; created_at: string };

function renderContent(text: string, cites: any[]) {
  // turn [S1] markers into superscript links to the cited record
  const parts = text.split(/(\[S\d+\])/g);
  return parts.map((p, i) => {
    const m = p.match(/^\[(S\d+)\]$/);
    if (!m) return <span key={i}>{p}</span>;
    const c = cites.find((x) => x.id === m[1]);
    return c ? <Link key={i} to={`/schemes/${c.scheme_id}`} className="mx-0.5 rounded bg-teal-50 px-1 text-xs font-semibold text-teal-700" title={`${c.scheme_name} – ${c.section}`}>{m[1]}</Link>
      : <span key={i} className="text-xs text-slate-400">{p}</span>;
  });
}

export default function Assistant() {
  const [sp] = useSearchParams();
  const [status, setStatus] = useState<any>(null);
  const [sessions, setSessions] = useState<any[]>([]);
  const [active, setActive] = useState<number | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState(sp.get("q") || "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const loadSessions = () => api<any[]>("/api/assistant/sessions").then((s) => { setSessions(s); return s; });
  useEffect(() => {
    api("/api/assistant/status").then(setStatus).catch(() => {});
    loadSessions().then((s) => { if (s[0] && !sp.get("q")) open(s[0].id); });
  }, []); // eslint-disable-line
  useEffect(() => { endRef.current?.scrollIntoView?.({ behavior: "smooth" }); }, [msgs, busy]);

  const open = async (id: number) => { setActive(id); const s = await api<any>(`/api/assistant/sessions/${id}`); setMsgs(s.messages); };
  const newSession = async () => { const s = await api<any>("/api/assistant/sessions", { body: {} }); setActive(s.id); setMsgs([]); await loadSessions(); return s.id as number; };
  const remove = async (id: number) => {
    if (!confirm("Delete this conversation?")) return;
    await api(`/api/assistant/sessions/${id}`, { method: "DELETE" });
    if (active === id) { setActive(null); setMsgs([]); }
    loadSessions();
  };
  const send = async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setBusy(true); setErr(null); setInput("");
    try {
      const sid = active ?? (await newSession());
      setMsgs((m) => [...m, { id: -Date.now(), role: "user", content: q, citations: [], meta: {}, created_at: "" }]);
      const reply = await api<Msg>(`/api/assistant/sessions/${sid}/messages`, { body: { message: q } });
      setMsgs((m) => [...m, reply]);
      loadSessions();
    } catch (e) { setErr((e as Error).message); setInput(q); } finally { setBusy(false); }
  };
  const submit = (e: FormEvent) => { e.preventDefault(); send(input); };
  const answerFacts = async (facts: Record<string, unknown>) => {
    await api("/api/profile/facts", { body: { facts } });
    const last = [...msgs].reverse().find((m) => m.role === "user");
    if (last) await send(last.content);
  };

  return (
    <div className="page">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div><p className="eyebrow">StartupConnect AI</p><h1 className="text-3xl font-bold">Ask about opportunities</h1></div>
        {status && <Badge tone={status.llm_available ? "teal" : "amber"}>{status.llm_available ? `AI model: ${status.provider}` : "AI model offline – answers from verified records only"}</Badge>}
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[240px_1fr]">
        <Card className="h-fit">
          <div className="border-b border-slate-100 p-3"><Button size="sm" className="w-full" onClick={newSession}><Plus className="h-4 w-4" />New conversation</Button></div>
          <ul className="max-h-[60vh] overflow-y-auto">{sessions.map((s) => (
            <li key={s.id} className={cn("group flex items-center justify-between gap-1 px-3 py-2 text-sm", active === s.id && "bg-teal-50")}>
              <button className="min-w-0 truncate text-left" onClick={() => open(s.id)}>{s.title}</button>
              <button aria-label="Delete conversation" className="text-slate-400 hover:text-red-600" onClick={() => remove(s.id)}><Trash2 className="h-3.5 w-3.5" /></button>
            </li>
          ))}{!sessions.length && <li className="p-3 text-xs text-slate-500">No conversations yet.</li>}</ul>
        </Card>
        <Card className="flex min-h-[60vh] flex-col">
          <div className="flex-1 space-y-4 overflow-y-auto p-5" aria-live="polite">
            {!msgs.length && status && (
              <div>
                <p className="text-sm text-slate-600">Try one of these questions:</p>
                <div className="mt-3 flex flex-wrap gap-2">{status.suggested_questions.map((q: string) => (
                  <button key={q} onClick={() => send(q)} className="rounded-full border border-slate-200 px-3 py-1.5 text-sm hover:border-teal-400">{q}</button>
                ))}</div>
              </div>
            )}
            {msgs.map((m) => (
              <div key={m.id} className={cn("flex gap-3", m.role === "user" && "flex-row-reverse")}>
                <div className={cn("flex h-8 w-8 shrink-0 items-center justify-center rounded-full", m.role === "user" ? "bg-navy-900 text-white" : "bg-teal-100 text-teal-700")}>
                  {m.role === "user" ? <UserIcon className="h-4 w-4" /> : <Bot className="h-4 w-4" />}</div>
                <div className={cn("max-w-[85%] rounded-xl px-4 py-3 text-sm", m.role === "user" ? "bg-navy-900 text-white" : "bg-slate-50")}>
                  <div className="whitespace-pre-line">{m.role === "assistant" ? renderContent(m.content, m.citations) : m.content}</div>
                  {m.role === "assistant" && (
                    <div className="mt-3 space-y-3 border-t border-slate-200 pt-3">
                      {m.meta?.recommended?.length > 0 && <div className="flex flex-wrap gap-2">{m.meta.recommended.slice(0, 5).map((r: any) => (
                        <Link key={r.scheme_id} to={`/schemes/${r.scheme_id}`} className="flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs hover:border-teal-400">
                          {r.name} <EligibilityBadge status={r.status} />{r.is_demo && <DemoBadge />}</Link>))}</div>}
                      {m.citations.length > 0 && <details className="text-xs"><summary className="cursor-pointer font-semibold text-slate-600">Sources ({m.citations.length})</summary>
                        <ul className="mt-1 space-y-1">{m.citations.map((c) => <li key={c.id}><strong>[{c.id}]</strong> <Link to={`/schemes/${c.scheme_id}`} className="text-teal-700 underline">{c.scheme_name}</Link> · {c.section}{c.is_demo && " · demo data"}<p className="text-slate-500">“{c.snippet}”</p></li>)}</ul></details>}
                      {m.meta?.follow_up_questions?.length > 0 && <div><p className="text-xs font-semibold text-slate-600">Answer to refine your results:</p><FollowUpQuestions questions={m.meta.follow_up_questions} onAnswer={answerFacts} /></div>}
                      {m.meta?.suggestions?.length > 0 && <ul className="list-disc pl-4 text-xs text-slate-600">{m.meta.suggestions.map((s: string) => <li key={s}>{s}</li>)}</ul>}
                      <p className="text-[11px] text-slate-400">{m.meta?.mode === "llm" ? "Generated by the AI model from cited records" : "Answer composed from verified records"}{m.meta?.fallback_reason ? ` · ${m.meta.fallback_reason}` : ""}{m.meta?.latency_ms ? ` · ${m.meta.latency_ms} ms` : ""}</p>
                    </div>
                  )}
                </div>
              </div>
            ))}
            {busy && <Spinner label="Thinking…" />}
            <div ref={endRef} />
          </div>
          {err && <div className="px-5"><Alert tone="error">{err}</Alert></div>}
          <form onSubmit={submit} className="flex gap-2 border-t border-slate-100 p-4">
            <Textarea aria-label="Your question" rows={2} maxLength={2000} value={input} onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }}
              placeholder="Ask about schemes, eligibility, documents or deadlines…" className="flex-1" />
            <Button type="submit" loading={busy} aria-label="Send"><Send className="h-4 w-4" /></Button>
          </form>
          <div className="px-4 pb-3"><Disclaimer /><p className="mt-1 text-xs text-slate-500">Do not share confidential information you are not comfortable storing. Answers are guidance and may be incomplete – always check the official source.</p></div>
        </Card>
      </div>
    </div>
  );
}
