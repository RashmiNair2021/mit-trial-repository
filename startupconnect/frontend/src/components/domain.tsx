import { Link } from "react-router-dom";
import { useEffect, useState } from "react";
import { AlertTriangle, Check, CircleHelp, ExternalLink, Globe2, Lightbulb, Microscope, PackageOpen, Rocket, Scale, TrendingUp, X } from "lucide-react";
import { Badge, Button } from "./ui";
import { deadlineText, fmtDate, money } from "@/lib/format";
import { labelOf, useVocab } from "@/lib/vocab";
import { getCompare, toggleCompare } from "@/lib/compare";
import { cn } from "@/lib/utils";

export type EligStatus = "potentially_eligible" | "more_info_needed" | "not_eligible";
export const STATUS_META: Record<EligStatus, { label: string; tone: "teal" | "amber" | "slate"; help: string }> = {
  potentially_eligible: { label: "Potentially Eligible", tone: "teal", help: "All known criteria appear to be met." },
  more_info_needed: { label: "More Information Needed", tone: "amber", help: "We need a few more details to decide." },
  not_eligible: { label: "Not Eligible", tone: "slate", help: "A criterion is clearly not met, and we say which one." },
};

export function EligibilityBadge({ status }: { status: EligStatus }) {
  const m = STATUS_META[status];
  return <Badge tone={m.tone} title={m.help}>{m.label}</Badge>;
}

export function DemoBadge() {
  return <Badge tone="demo" title="Synthetic demonstration data – not a real funding offer">Demo data</Badge>;
}

export function DemoBanner() {
  return (
    <div className="rounded-t-xl bg-amberx-50 px-5 py-2 text-xs font-semibold uppercase tracking-wide text-amberx-700">
      Demonstration data · An invented scheme, not a real offer
    </div>
  );
}

export function Disclaimer({ text }: { text?: string }) {
  return (
    <p className="text-xs text-slate-500">
      <Scale className="mr-1 inline h-3.5 w-3.5" aria-hidden />
      {text || "StartupConnect provides preliminary eligibility guidance. The respective funding authority makes the final eligibility and funding decision."}
    </p>
  );
}

export function CompareToggle({ id }: { id: number }) {
  const [on, setOn] = useState(getCompare().includes(id));
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    const h = () => setOn(getCompare().includes(id));
    window.addEventListener("sc-compare", h);
    return () => window.removeEventListener("sc-compare", h);
  }, [id]);
  return (
    <label className="flex cursor-pointer items-center gap-1.5 text-xs text-slate-600" title={err || "Add to comparison"}>
      <input type="checkbox" className="accent-teal-600" checked={on} onChange={() => {
        const r = toggleCompare(id); setErr(r.error || null); if (r.error) alert(r.error);
      }} /> Compare
    </label>
  );
}

export type SchemeBrief = {
  id: number; name: string; summary: string | null; organisation: { name: string } | null; geographic_scope: string;
  funding_type: string | null; funding_max: number | null; currency: string | null; closes_at: string | null; opens_at: string | null;
  application_status: string; is_demo: boolean; last_verified_at: string | null; official_url: string | null;
  sectors: string[]; stages: string[]; eligible_states: string[];
};

export function SchemeCard({ s, status, score, reasons, missing, compact }: {
  s: SchemeBrief; status?: EligStatus; score?: number; reasons?: string[]; missing?: string[]; compact?: boolean;
}) {
  const v = useVocab();
  return (
    <article className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-teal-300">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Link to={`/schemes/${s.id}`} className="font-semibold text-navy-900 hover:text-teal-700">{s.name}</Link>
          <p className="mt-0.5 text-xs text-slate-500">
            {titleScope(s.geographic_scope)} · {labelOf(v?.funding_types, s.funding_type) || "Support"} · {deadlineText(s)}
          </p>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1">
          {status && <EligibilityBadge status={status} />}
          {s.is_demo && <DemoBadge />}
        </div>
      </div>
      {!compact && s.summary && <p className="mt-2 line-clamp-2 text-sm text-slate-600">{s.summary}</p>}
      {!compact && (
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
          <span><strong className="text-navy-800">{s.funding_max ? `Up to ${money(s.funding_max, s.currency)}` : "Non-financial / not stated"}</strong></span>
          {s.organisation && <span>{s.organisation.name}</span>}
          {typeof score === "number" && <span title="Relevance indicator based on your profile – not a probability of funding approval">Match score <strong className="text-teal-700">{Math.round(score)}</strong>/100</span>}
        </div>
      )}
      {!compact && reasons && reasons.length > 0 && (
        <ul className="mt-2 space-y-0.5 text-xs text-slate-600">
          {reasons.slice(0, 3).map((r) => <li key={r} className="flex gap-1"><Check className="h-3.5 w-3.5 text-teal-600" />{r}</li>)}
        </ul>
      )}
      {!compact && missing && missing.length > 0 && (
        <p className="mt-1 text-xs text-amberx-700"><AlertTriangle className="mr-1 inline h-3.5 w-3.5" />Needs: {missing.join(", ")}</p>
      )}
      {!compact && (
        <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2 text-xs text-slate-500">
          <span>Last verified {fmtDate(s.last_verified_at)}</span>
          <CompareToggle id={s.id} />
        </div>
      )}
    </article>
  );
}

export const titleScope = (s: string) => ({ national: "National", state: "State", international: "International" } as Record<string, string>)[s] || s;

type Criterion = { rule_key: string; label: string; outcome: "met" | "not_met" | "unknown"; mandatory: boolean; kind: string;
  evidence: { quote: string; url: string | null; page: number | null } | null };
export type Assessment = {
  status: EligStatus; criteria: Criterion[]; information_required: { fact: string; label: string; question: string; type: string; options: string[] | null }[];
  missing_documents: { code: string; name: string; mandatory: boolean }[]; notices: string[]; next_steps: string[];
  conflicts: string[]; disclaimer: string;
};

export function EligibilityPanel({ a, onAnswer }: { a: Assessment; onAnswer?: (facts: Record<string, unknown>) => Promise<void> }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-navy-700">Your eligibility check</h3>
        <EligibilityBadge status={a.status} />
      </div>
      <ul className="space-y-1.5 text-sm">
        {a.criteria.map((c) => (
          <li key={c.rule_key} className="flex gap-2">
            {c.outcome === "met" ? <Check className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" aria-label="Met" /> :
              c.outcome === "not_met" ? <X className="mt-0.5 h-4 w-4 shrink-0 text-red-600" aria-label="Not met" /> :
                <CircleHelp className="mt-0.5 h-4 w-4 shrink-0 text-amberx-700" aria-label="Unknown" />}
            <div>
              <span className={cn("font-semibold", c.outcome === "met" ? "text-teal-700" : c.outcome === "not_met" ? "text-red-700" : "text-amberx-700")}>
                {c.outcome === "met" ? "Met" : c.outcome === "not_met" ? "Not met" : "Unknown"}:
              </span>{" "}
              {c.kind === "exclusion" ? (c.outcome === "met" ? "Not excluded – " : "Excluded – ") : ""}{c.label}
              {!c.mandatory && <span className="text-xs text-slate-500"> (desirable)</span>}
              {c.evidence && (
                <details className="text-xs text-slate-500">
                  <summary className="cursor-pointer">Official evidence</summary>
                  <blockquote className="mt-1 border-l-2 border-teal-300 pl-2 italic">“{c.evidence.quote}”</blockquote>
                  {c.evidence.url && <a className="text-teal-700 underline" href={c.evidence.url} target="_blank" rel="noopener noreferrer">Source document</a>}
                </details>
              )}
            </div>
          </li>
        ))}
        {a.missing_documents.map((d) => (
          <li key={d.code} className="flex gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amberx-700" />
            <span><span className="font-semibold text-amberx-700">Missing document:</span> {d.name}</span></li>
        ))}
      </ul>
      {a.notices.map((n) => <p key={n} className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-600">{n}</p>)}
      {a.information_required.length > 0 && onAnswer && <FollowUpQuestions questions={a.information_required} onAnswer={onAnswer} />}
      {a.next_steps.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Suggested next steps</p>
          <ol className="mt-1 list-decimal space-y-0.5 pl-5 text-sm text-slate-700">{a.next_steps.map((s) => <li key={s}>{s}</li>)}</ol>
        </div>
      )}
      <Disclaimer text={a.disclaimer} />
    </div>
  );
}

export function FollowUpQuestions({ questions, onAnswer }: { questions: Assessment["information_required"]; onAnswer: (f: Record<string, unknown>) => Promise<void> }) {
  const v = useVocab();
  const [vals, setVals] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    const facts: Record<string, unknown> = {};
    for (const q of questions) {
      const raw = vals[q.fact];
      if (raw === undefined || raw === "") continue;
      facts[q.fact] = q.type === "bool" ? raw === "true" : q.type === "int" || q.type === "float" ? Number(raw) : q.type === "list" ? [raw] : raw;
    }
    if (!Object.keys(facts).length) return;
    setBusy(true);
    try { await onAnswer(facts); } finally { setBusy(false); }
  };
  return (
    <div className="rounded-lg border border-amberx-100 bg-amberx-50/50 p-3">
      <p className="text-sm font-semibold text-amberx-700">A few details will complete this check</p>
      <div className="mt-2 grid gap-3 sm:grid-cols-2">
        {questions.map((q) => (
          <div key={q.fact}>
            <label className="label text-xs" htmlFor={`q-${q.fact}`}>{q.question}</label>
            {q.type === "bool" ? (
              <select id={`q-${q.fact}`} className="h-9 w-full rounded-md border border-slate-300 px-2 text-sm" value={vals[q.fact] ?? ""}
                onChange={(e) => setVals({ ...vals, [q.fact]: e.target.value })}>
                <option value="">Select…</option><option value="true">Yes</option><option value="false">No</option>
              </select>
            ) : q.options ? (
              <select id={`q-${q.fact}`} className="h-9 w-full rounded-md border border-slate-300 px-2 text-sm" value={vals[q.fact] ?? ""}
                onChange={(e) => setVals({ ...vals, [q.fact]: e.target.value })}>
                <option value="">Select…</option>
                {q.options.map((o) => <option key={o} value={o}>{labelOf([...(v?.applicant_types || []), ...(v?.sectors || []), ...(v?.stages.map((s) => ({ code: s.code, label: s.label })) || [])], o)}</option>)}
              </select>
            ) : (
              <input id={`q-${q.fact}`} type={q.type === "int" || q.type === "float" ? "number" : "text"} className="h-9 w-full rounded-md border border-slate-300 px-2 text-sm"
                value={vals[q.fact] ?? ""} onChange={(e) => setVals({ ...vals, [q.fact]: e.target.value })} />
            )}
          </div>
        ))}
      </div>
      <Button size="sm" className="mt-3" onClick={submit} loading={busy}>Save answers and re-check</Button>
      <p className="mt-1 text-xs text-slate-500">Answers are saved to your private profile and reused for other opportunities.</p>
    </div>
  );
}

const STAGE_ICONS: Record<string, typeof Lightbulb> = { idea: Lightbulb, poc: Microscope, prototype: PackageOpen, startup_formation: Rocket, business_growth: TrendingUp, global_expansion: Globe2 };

export function JourneyViz({ current, onSelect, selected, dark }: { current?: string | null; selected?: string | null; onSelect?: (code: string) => void; dark?: boolean }) {
  const v = useVocab();
  const stages = v?.stages || [];
  const curOrder = stages.find((s) => s.code === current)?.order ?? 0;
  return (
    <ol className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6" aria-label="Innovation journey">
      {stages.map((s) => {
        const Icon = STAGE_ICONS[s.code] || Lightbulb;
        const isCur = s.code === current;
        const isSel = s.code === selected;
        const past = curOrder > 0 && s.order < curOrder;
        const next = curOrder > 0 && s.order === curOrder + 1;
        return (
          <li key={s.code}>
            <button type="button" onClick={() => onSelect?.(s.code)} disabled={!onSelect}
              className={cn("flex h-full w-full flex-col items-start rounded-xl border p-3 text-left transition",
                dark ? "border-white/10 bg-white/5 text-white hover:bg-white/10" : "border-slate-200 bg-white hover:border-teal-400",
                isCur && "ring-2 ring-teal-400", isSel && !dark && "border-teal-500 bg-teal-50", past && "opacity-70")}>
              <span className={cn("flex h-9 w-9 items-center justify-center rounded-full", isCur ? "bg-teal-500 text-white" : dark ? "bg-teal-500/80 text-white" : "bg-teal-50 text-teal-700")}>
                <Icon className="h-4 w-4" aria-hidden />
              </span>
              <span className={cn("mt-2 text-xs font-semibold", dark ? "text-teal-300" : "text-teal-700")}>0{s.order}</span>
              <span className="font-semibold">{s.label}</span>
              <span className={cn("mt-1 text-xs", dark ? "text-slate-300" : "text-slate-500")}>{s.support.join(" · ")}</span>
              <span className={cn("mt-1 text-[11px]", dark ? "text-slate-400" : "text-slate-400")}>Indicative TRL {s.trl_min}–{s.trl_max}</span>
              {isCur && <Badge tone="teal" className="mt-2">You are here</Badge>}
              {next && <Badge tone="navy" className="mt-2">Next stage</Badge>}
            </button>
          </li>
        );
      })}
    </ol>
  );
}

export function OfficialLink({ url, label = "Apply on official site", demo }: { url: string | null; label?: string; demo?: boolean }) {
  if (!url) return <Button disabled variant="outline">Official link not verified</Button>;
  return (
    <a href={url} target="_blank" rel="noopener noreferrer"
      onClick={(e) => { if (demo && !confirm("This is a synthetic demonstration scheme. The link goes to a placeholder page (example.org), not a real portal. Continue?")) e.preventDefault(); }}
      className="inline-flex h-10 items-center gap-2 rounded-lg bg-teal-600 px-4 text-sm font-semibold text-white hover:bg-teal-700">
      {label} <ExternalLink className="h-4 w-4" aria-hidden />
    </a>
  );
}
