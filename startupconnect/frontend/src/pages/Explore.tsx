import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { Filter, Search, X } from "lucide-react";
import { Alert, Badge, Button, Card, Checkbox, Empty, Field, Input, Select, Spinner } from "@/components/ui";
import { Disclaimer, SchemeCard, STATUS_META, type EligStatus, type SchemeBrief } from "@/components/domain";
import { api, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { labelOf, useVocab } from "@/lib/vocab";

const FILTER_KEYS = ["scope", "state", "applicant_type", "sector", "funding_type", "stage", "support_type", "category",
  "min_amount", "max_amount", "status", "eligibility_status", "deadline_before", "include_closed", "sort"] as const;

type Result = { scheme: SchemeBrief; eligibility: any; match_score: number; rank_score: number; reasons: string[]; evidence: { section: string; text: string }[] };

export default function Explore() {
  const v = useVocab();
  const { user } = useAuth();
  const [sp, setSp] = useSearchParams();
  const [q, setQ] = useState(sp.get("q") || "");
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [showFilters, setShowFilters] = useState(false);
  const params = useMemo(() => Object.fromEntries(sp.entries()), [sp]);

  useEffect(() => {
    setLoading(true); setErr(null);
    api(`/api/schemes${qs({ ...params, limit: 50 })}`).then(setData).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  }, [params]);

  const setParam = (k: string, val: string | null) => {
    const n = new URLSearchParams(sp);
    if (val === null || val === "") n.delete(k); else n.set(k, val);
    setSp(n, { replace: true });
  };
  const submit = (e: FormEvent) => { e.preventDefault(); setParam("q", q.trim() || null); };
  const clear = () => { setQ(""); setSp(new URLSearchParams(), { replace: true }); };
  const active = FILTER_KEYS.filter((k) => sp.get(k) && k !== "sort");
  const parsed = data?.parsed || {};
  const parsedChips: string[] = [];
  if (parsed.applicant_type) parsedChips.push(labelOf(v?.applicant_types, parsed.applicant_type));
  if (parsed.state) parsedChips.push(parsed.state);
  if (parsed.stage) parsedChips.push(labelOf(v?.stages, parsed.stage));
  (parsed.sectors || []).forEach((s: string) => parsedChips.push(labelOf(v?.sectors, s)));
  (parsed.support_types || []).forEach((s: string) => parsedChips.push(labelOf(v?.support_types, s)));
  (parsed.funding_types || []).forEach((s: string) => parsedChips.push(labelOf(v?.funding_types, s)));
  if (parsed.scope) parsedChips.push(parsed.scope);
  if (parsed.closes_before) parsedChips.push(`closes before ${parsed.closes_before}`);

  const sel = (k: string, label: string, opts: { code: string; label: string }[]) => (
    <Field label={label} htmlFor={`f-${k}`}>
      <Select id={`f-${k}`} value={sp.get(k) || ""} onChange={(e) => setParam(k, e.target.value)}>
        <option value="">Any</option>{opts.map((o) => <option key={o.code} value={o.code}>{o.label}</option>)}
      </Select>
    </Field>
  );

  const filters = v && (
    <div className="space-y-3">
      {sel("scope", "Level", [{ code: "national", label: "National" }, { code: "state", label: "State" }, { code: "international", label: "International" }])}
      {sel("state", "State", v.states.map((s) => ({ code: s, label: s })))}
      {sel("applicant_type", "Applicant type", v.applicant_types)}
      {sel("sector", "Sector", v.sectors)}
      {sel("stage", "Stage", v.stages.map((s) => ({ code: s.code, label: s.label })))}
      {sel("funding_type", "Funding type", v.funding_types)}
      {sel("support_type", "Support type", v.support_types)}
      {sel("category", "Category", v.categories)}
      {sel("status", "Application status", ["open", "upcoming", "rolling", "closed", "unknown"].map((c) => ({ code: c, label: c.replace("_", " ") })))}
      {user && sel("eligibility_status", "Eligibility", (Object.keys(STATUS_META) as EligStatus[]).map((c) => ({ code: c, label: STATUS_META[c].label })))}
      <div className="grid grid-cols-2 gap-2">
        <Field label="Min amount (INR)" htmlFor="f-min"><Input id="f-min" type="number" min={0} defaultValue={sp.get("min_amount") || ""} onBlur={(e) => setParam("min_amount", e.target.value)} /></Field>
        <Field label="Max amount (INR)" htmlFor="f-max"><Input id="f-max" type="number" min={0} defaultValue={sp.get("max_amount") || ""} onBlur={(e) => setParam("max_amount", e.target.value)} /></Field>
      </div>
      <Field label="Deadline before" htmlFor="f-dl"><Input id="f-dl" type="date" value={sp.get("deadline_before") || ""} onChange={(e) => setParam("deadline_before", e.target.value)} /></Field>
      <Checkbox id="f-closed" checked={sp.get("include_closed") === "true"} onChange={(c) => setParam("include_closed", c ? "true" : null)} label="Include closed opportunities" />
      {active.length > 0 && <Button variant="ghost" size="sm" onClick={clear}><X className="h-4 w-4" />Clear all</Button>}
    </div>
  );

  const results: Result[] = data?.results || [];
  return (
    <div className="page">
      <p className="eyebrow">Explore</p>
      <h1 className="text-3xl font-bold">Find opportunities</h1>
      <form onSubmit={submit} role="search" className="mt-4 flex gap-2">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" aria-hidden />
          <Input aria-label="Search opportunities" className="pl-9" value={q} onChange={(e) => setQ(e.target.value)}
            placeholder="Describe your need, e.g. 'women-led healthtech startup in Karnataka needing seed funding'" />
        </div>
        <Button type="submit">Search</Button>
        <Button type="button" variant="outline" className="lg:hidden" onClick={() => setShowFilters(!showFilters)}><Filter className="h-4 w-4" />Filters</Button>
      </form>
      {parsedChips.length > 0 && (
        <p className="mt-2 flex flex-wrap items-center gap-1 text-xs text-slate-600">We understood: {parsedChips.map((c) => <Badge key={c} tone="navy">{c}</Badge>)}
          <span className="text-slate-400">({data?.understanding?.method})</span></p>
      )}
      <div className="mt-6 grid gap-6 lg:grid-cols-[260px_1fr]">
        <aside className={`${showFilters ? "" : "hidden"} lg:block`}><Card className="p-4">{filters}</Card></aside>
        <section>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-slate-600" aria-live="polite">
              {loading ? "Searching…" : data ? <>{data.total} opportunities{user && data.counts && <> · <span className="text-teal-700">{data.counts.potentially_eligible} potentially eligible</span> · <span className="text-amberx-700">{data.counts.more_info_needed} need info</span> · {data.counts.not_eligible} not eligible</>}</> : ""}
            </p>
            <Select aria-label="Sort" className="w-44" value={sp.get("sort") || "relevance"} onChange={(e) => setParam("sort", e.target.value === "relevance" ? null : e.target.value)}>
              <option value="relevance">Best match</option><option value="deadline">Deadline soonest</option><option value="amount">Highest amount</option><option value="recent">Newest</option>
            </Select>
          </div>
          {err && <Alert tone="error">{err}</Alert>}
          {!user && <div className="mb-3"><Alert tone="info">Log in and complete your profile to see personalised eligibility for each opportunity.</Alert></div>}
          {loading && !data ? <Spinner /> : results.length === 0 ? (
            <Empty title="No matching opportunities">Try removing a filter, including closed opportunities, or describing your need differently.</Empty>
          ) : (
            <div className="space-y-3">
              {results.map((o) => (
                <div key={o.scheme.id}>
                  <SchemeCard s={o.scheme} status={user ? o.eligibility.status : undefined} score={user ? o.match_score : undefined}
                    reasons={user ? o.reasons : undefined}
                    missing={user ? (o.eligibility.information_required || []).map((x: any) => x.label).slice(0, 3) : undefined} />
                  {sp.get("q") && o.evidence?.[0] && (
                    <p className="mx-4 -mt-1 rounded-b-lg bg-slate-50 px-3 py-1.5 text-xs text-slate-500">Matched in {o.evidence[0].section}: “{o.evidence[0].text.slice(0, 160)}…”</p>
                  )}
                </div>
              ))}
            </div>
          )}
          {data?.latency_ms !== undefined && <p className="mt-3 text-right text-xs text-slate-400">{data.latency_ms} ms</p>}
          <div className="mt-4"><Disclaimer /></div>
        </section>
      </div>
    </div>
  );
}
