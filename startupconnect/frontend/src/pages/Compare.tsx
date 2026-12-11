import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Alert, Button, Empty, Spinner } from "@/components/ui";
import { DemoBadge, Disclaimer, EligibilityBadge, OfficialLink, titleScope } from "@/components/domain";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { clearCompare, getCompare, toggleCompare } from "@/lib/compare";
import { deadlineText, fmtDate, money } from "@/lib/format";
import { labelOf, useVocab } from "@/lib/vocab";

export default function Compare() {
  const { user } = useAuth();
  const v = useVocab();
  const [ids, setIds] = useState<number[]>(getCompare());
  const [data, setData] = useState<any[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    const h = () => setIds(getCompare());
    window.addEventListener("sc-compare", h);
    return () => window.removeEventListener("sc-compare", h);
  }, []);
  useEffect(() => {
    if (ids.length < 2) { setData(null); return; }
    setErr(null);
    api<any>("/api/compare", { body: { scheme_ids: ids } }).then((r) => setData(r.schemes)).catch((e) => setErr(e.message));
  }, [ids]);

  if (ids.length < 2)
    return <div className="page max-w-xl"><Empty title="Select 2 to 4 opportunities to compare">Tick “Compare” on opportunity cards in Explore or on your dashboard.
      <div className="mt-4"><Link to="/explore"><Button>Explore opportunities</Button></Link></div></Empty></div>;
  if (err) return <div className="page"><Alert tone="error">{err}</Alert></div>;
  if (!data) return <div className="page"><Spinner /></div>;

  const rows: [string, (s: any) => React.ReactNode][] = [
    ...(user ? [["Your eligibility", (s: any) => <EligibilityBadge status={s.eligibility.status} />] as [string, (s: any) => React.ReactNode]] : []),
    ["Organisation", (s) => s.organisation?.name],
    ["Level", (s) => `${titleScope(s.geographic_scope)}${s.eligible_states?.length ? ` (${s.eligible_states.join(", ")})` : ""}`],
    ["Funding type", (s) => labelOf(v?.funding_types, s.funding_type)],
    ["Amount", (s) => s.funding_max ? `Up to ${money(s.funding_max, s.currency)}` : "Not stated"],
    ["Deadline", (s) => deadlineText(s)],
    ["Stages", (s) => s.stages.map((x: string) => labelOf(v?.stages, x)).join(", ")],
    ["Sectors", (s) => s.sectors.map((x: string) => labelOf(v?.sectors, x)).join(", ") || "Sector-agnostic"],
    ["Who can apply", (s) => (s.applicant_types || []).map((x: string) => labelOf(v?.applicant_types, x)).join(", ")],
    ["Support", (s) => (s.support_types || []).map((x: string) => labelOf(v?.support_types, x)).join(", ")],
    ["Documents", (s) => (s.required_documents || []).map((d: any) => d.name).join(", ")],
    ...(user ? [["What you're missing", (s: any) => [...s.eligibility.information_required.map((q: any) => q.label), ...s.eligibility.missing_documents.map((d: any) => d.name)].join(", ") || "Nothing identified"] as [string, (s: any) => React.ReactNode]] : []),
    ["Last verified", (s) => fmtDate(s.last_verified_at)],
    ["", (s) => <OfficialLink url={s.application_url || s.official_url} demo={s.is_demo} />],
  ];
  return (
    <div className="page">
      <div className="flex items-end justify-between"><div><p className="eyebrow">Compare</p><h1 className="text-3xl font-bold">Side-by-side comparison</h1></div>
        <Button variant="ghost" onClick={() => { clearCompare(); }}>Clear</Button></div>
      <div className="mt-6 overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full min-w-[720px] text-sm">
          <thead><tr className="border-b border-slate-200 bg-slate-50">
            <th className="w-44 p-3 text-left" scope="col"><span className="sr-only">Attribute</span></th>
            {data.map((s) => <th key={s.id} scope="col" className="p-3 text-left align-top">
              <Link to={`/schemes/${s.id}`} className="font-semibold text-navy-900 hover:text-teal-700">{s.name}</Link>
              <div className="mt-1 flex items-center gap-2">{s.is_demo && <DemoBadge />}<button className="text-xs text-slate-500 underline" onClick={() => toggleCompare(s.id)}>Remove</button></div>
            </th>)}
          </tr></thead>
          <tbody>{rows.map(([label, f], i) => (
            <tr key={i} className="border-b border-slate-100 last:border-0"><th scope="row" className="p-3 text-left align-top font-medium text-slate-500">{label}</th>
              {data.map((s) => <td key={s.id} className="p-3 align-top">{f(s)}</td>)}</tr>
          ))}</tbody>
        </table>
      </div>
      <div className="mt-4"><Disclaimer /></div>
    </div>
  );
}
