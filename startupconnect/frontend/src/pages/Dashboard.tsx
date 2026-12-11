import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Bell, CalendarClock, Sparkles } from "lucide-react";
import { Alert, Badge, Button, Card, CardBody, CardHeader, CardTitle, Empty, Select, Spinner } from "@/components/ui";
import { DemoBadge, Disclaimer, JourneyViz, SchemeCard, type SchemeBrief } from "@/components/domain";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate, titleCase } from "@/lib/format";
import { labelOf, useVocab } from "@/lib/vocab";

type Rec = { scheme: SchemeBrief; eligibility: any; match_score: number; reasons: string[] };

export default function Dashboard() {
  const { user, refresh } = useAuth();
  const v = useVocab();
  const nav = useNavigate();
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [tab, setTab] = useState<"potentially_eligible" | "more_info_needed">("potentially_eligible");
  const load = () => api("/api/dashboard").then(setD).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);
  if (err) return <div className="page"><Alert tone="error">{err}</Alert></div>;
  if (!d) return <div className="page"><Spinner /></div>;
  if (!d.onboarding_completed && user?.role === "user")
    return (
      <div className="page max-w-xl"><Empty title="Let's set up your innovation profile">
        <p>Answer five quick questions so we can match opportunities to you.</p>
        <Button className="mt-4" onClick={() => nav("/onboarding")}>Start onboarding</Button>
      </Empty></div>
    );
  const switchProject = async (id: string) => { await api(`/api/projects/${id}/activate`, { method: "POST" }); await refresh(); setD(null); load(); };
  const missing = (o: Rec) => [...(o.eligibility.information_required || []).map((q: any) => q.label), ...(o.eligibility.missing_documents || []).filter((m: any) => m.mandatory).map((m: any) => m.name)];
  return (
    <div className="page space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Dashboard</p>
          <h1 className="text-3xl font-bold">Welcome back, {user?.full_name.split(" ")[0]}</h1>
          {d.project && <p className="mt-1 text-sm text-slate-600">
            {d.project.title} · {labelOf(v?.stages, d.project.stage_code)} · {d.project.sectors.map((s: string) => labelOf(v?.sectors, s)).join(", ")}{d.project.trl ? ` · TRL ${d.project.trl}` : ""}
          </p>}
        </div>
        <div className="flex items-center gap-2">
          {d.projects.length > 1 && (
            <Select aria-label="Active project" value={d.project?.id} onChange={(e) => switchProject(e.target.value)} className="w-56">
              {d.projects.map((p: any) => <option key={p.id} value={p.id}>{p.title}</option>)}
            </Select>
          )}
          <Link to="/profile"><Button variant="outline">Edit profile</Button></Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[["Potentially eligible", d.counts.potentially_eligible, "text-teal-700"], ["More information needed", d.counts.more_info_needed, "text-amberx-700"],
          ["Saved opportunities", d.saved_summary.total, "text-navy-800"], ["Unread notifications", d.unread_notifications, "text-navy-800"]].map(([l, n, c]) => (
          <Card key={l as string} className="p-4"><p className="text-sm text-slate-500">{l}</p><p className={`mt-1 text-3xl font-bold ${c}`}>{n}</p></Card>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle><Sparkles className="mr-1 inline h-4 w-4 text-teal-600" />Recommended for you</CardTitle>
              <div className="flex gap-1 text-sm">
                {(["potentially_eligible", "more_info_needed"] as const).map((k) => (
                  <button key={k} onClick={() => setTab(k)} className={`rounded-full px-3 py-1 ${tab === k ? "bg-navy-900 text-white" : "bg-slate-100"}`}>
                    {k === "potentially_eligible" ? "Potentially eligible" : "More info needed"} ({d.counts[k]})
                  </button>
                ))}
              </div>
            </CardHeader>
            <CardBody className="space-y-3">
              {d[tab].length === 0 && <Empty title="Nothing here yet">Add more profile details or explore all opportunities.</Empty>}
              {d[tab].map((o: Rec) => <SchemeCard key={o.scheme.id} s={o.scheme} status={o.eligibility.status} score={o.match_score} reasons={o.reasons} missing={missing(o).slice(0, 3)} />)}
              <div className="flex justify-between pt-2 text-sm">
                <Link to="/explore" className="font-semibold text-teal-700">Explore all opportunities →</Link>
                <span className="text-xs text-slate-500">{d.counts.not_eligible} not eligible hidden</span>
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardHeader><CardTitle>Your innovation journey</CardTitle></CardHeader>
            <CardBody><JourneyViz current={d.project?.stage_code} onSelect={(c) => nav(`/explore?stage=${c}`)} />
              <p className="mt-2 text-xs text-slate-500">Select a stage to see opportunities for it.</p></CardBody>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader className="flex items-center justify-between"><CardTitle><CalendarClock className="mr-1 inline h-4 w-4 text-teal-600" />Upcoming deadlines</CardTitle>
              <Link to="/calendar" className="text-xs font-semibold text-teal-700">Calendar</Link></CardHeader>
            <ul className="divide-y divide-slate-100">
              {d.deadlines.map((s: any) => (
                <li key={s.id} className="flex items-center justify-between gap-2 px-5 py-2.5">
                  <div className="min-w-0"><Link to={`/schemes/${s.id}`} className="block truncate text-sm font-medium hover:text-teal-700">{s.name}</Link>
                    <p className="text-xs text-slate-500">{fmtDate(s.closes_at)} {s.saved ? "· saved" : "· matched"} {s.is_demo && <DemoBadge />}</p></div>
                  <Badge tone={s.days_left <= 7 ? "red" : s.days_left <= 30 ? "amber" : "slate"}>{s.days_left === 0 ? "Today" : `${s.days_left} days`}</Badge>
                </li>
              ))}
              {!d.deadlines.length && <li className="px-5 py-4 text-sm text-slate-500">No upcoming deadlines.</li>}
            </ul>
          </Card>
          <Card>
            <CardHeader className="flex items-center justify-between"><CardTitle>Saved opportunities</CardTitle><span className="text-xs text-slate-500">{d.saved_summary.open} open · {d.saved_summary.upcoming} upcoming</span></CardHeader>
            <CardBody className="space-y-2">
              {d.saved.slice(0, 5).map((s: SchemeBrief) => <SchemeCard key={s.id} s={s} compact />)}
              {!d.saved.length && <p className="text-sm text-slate-500">Save opportunities to get deadline reminders.</p>}
            </CardBody>
          </Card>
          <Card>
            <CardHeader className="flex items-center justify-between"><CardTitle>Application tracker</CardTitle><Link to="/tracker" className="text-xs font-semibold text-teal-700">Open</Link></CardHeader>
            <CardBody className="flex flex-wrap gap-1">
              {Object.keys(d.tracker).length ? Object.entries(d.tracker).map(([k, n]) => <Badge key={k} tone="navy">{titleCase(k)}: {n as number}</Badge>) : <p className="text-sm text-slate-500">No applications tracked yet.</p>}
            </CardBody>
          </Card>
          <Card>
            <CardHeader><CardTitle>Recently verified</CardTitle></CardHeader>
            <CardBody className="space-y-2">{d.recent.map((s: SchemeBrief) => <SchemeCard key={s.id} s={s} compact />)}</CardBody>
          </Card>
          <Link to="/notifications" className="flex items-center gap-2 text-sm font-semibold text-teal-700"><Bell className="h-4 w-4" />View notifications</Link>
        </div>
      </div>
      <Disclaimer />
    </div>
  );
}
