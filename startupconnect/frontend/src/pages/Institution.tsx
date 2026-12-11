import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { Alert, Card, Spinner } from "@/components/ui";
import { BarList } from "@/components/charts";
import { api } from "@/lib/api";
import { money } from "@/lib/format";

export default function Institution() {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api("/api/institution/analytics").then(setD).catch((e) => setErr(e.message)); }, []);
  if (err) return <div className="page"><Alert tone="error">{err}</Alert></div>;
  if (!d) return <div className="page"><Spinner /></div>;
  const rows = (xs: any[]) => xs.map((x) => ({ label: x.label, count: x.count }));
  return (
    <div className="page space-y-6">
      <div><p className="eyebrow">Institutional dashboard</p><h1 className="text-3xl font-bold">{d.institution?.name}</h1></div>
      <Alert tone="info"><ShieldCheck className="mr-1 inline h-4 w-4" />{d.privacy_note}</Alert>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {[["Members", d.members_total], ["Consenting to analytics", d.members_consenting], ["Opportunities saved", d.opportunities_saved],
          ["Applications tracked", d.applications_tracked], ["Selections reported", d.outcomes.selected_reported ?? "suppressed"]].map(([l, n]) => (
          <Card key={l as string} className="p-4"><p className="text-sm text-slate-500">{l}</p><p className="mt-1 text-2xl font-bold tabular-nums text-navy-900">{n}</p></Card>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <BarList title="Innovation pipeline by stage" rows={d.pipeline.map((p: any) => ({ label: p.stage, count: p.projects }))} />
        <BarList title="Projects by sector" rows={rows(d.sectors)} />
        <BarList title="Participation by applicant type" rows={rows(d.participation)} />
        <BarList title="Applications by status (self-reported)" rows={rows(d.applications_by_status)} note={d.outcomes.note} />
      </div>
      <Card className="p-4">
        <h2 className="mb-2 font-semibold">Most-followed opportunities</h2>
        {d.top_opportunities.length ? <ol className="list-decimal space-y-1 pl-5 text-sm">{d.top_opportunities.map((o: any) => <li key={o.scheme_id}><Link to={`/schemes/${o.scheme_id}`} className="text-teal-700 hover:underline">{o.name}</Link> · {o.interest} members</li>)}</ol>
          : <p className="text-sm text-slate-500">No opportunity is followed by enough members to show.</p>}
        <p className="mt-3 text-sm">Funding reported by selected members: <strong>{d.outcomes.funding_reported_inr != null ? money(d.outcomes.funding_reported_inr) : "suppressed or none"}</strong></p>
      </Card>
    </div>
  );
}
