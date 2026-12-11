import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BellRing, CheckCircle2, ClipboardCheck, Compass, ExternalLink, Search, ShieldCheck, Sparkles } from "lucide-react";
import { JourneyViz } from "@/components/domain";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useVocab } from "@/lib/vocab";

const FLOW = [
  { k: "Discover", icon: Compass, t: "Tell us about your innovation in five simple questions and see opportunities matched to your profile." },
  { k: "Qualify", icon: ClipboardCheck, t: "Understand what you meet and what is missing, criterion by criterion, with official evidence." },
  { k: "Apply", icon: ExternalLink, t: "Go straight to the official scheme portal. StartupConnect never submits applications for you." },
  { k: "Grow", icon: BellRing, t: "Get deadline reminders and alerts as you move from idea to global enterprise." },
];
const BENEFITS = [
  ["Centralised discovery", "One place instead of dozens of separate websites."],
  ["Personalised recommendations", "Ranked for your sector, stage, location and needs – with reasons."],
  ["Clear eligibility explanations", "Met, missing and not-met criteria in plain language."],
  ["Verified information", "Every listing links to its official source and shows when it was last checked."],
  ["Timely reminders", "Alerts 30, 15, 7, 3 and 1 day before deadlines you care about."],
];

export default function Landing() {
  const [q, setQ] = useState("");
  const [stats, setStats] = useState<any>(null);
  const nav = useNavigate();
  const { user } = useAuth();
  const v = useVocab();
  useEffect(() => { api("/api/meta/stats").then(setStats).catch(() => {}); }, []);
  const submit = (e: FormEvent) => { e.preventDefault(); nav(`/explore?q=${encodeURIComponent(q)}`); };
  return (
    <div>
      <section className="bg-navy-900 text-white">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:px-8 lg:py-24">
          <div>
            <p className="eyebrow text-teal-300">From ideas to opportunities</p>
            <h1 className="mt-3 text-4xl font-bold sm:text-5xl">StartupConnect</h1>
            <p className="mt-3 text-xl text-slate-200">Your Gateway to Startup Opportunities</p>
            <div className="mt-5 flex flex-wrap gap-2">
              {FLOW.map((f) => <span key={f.k} className="rounded-full bg-teal-400 px-4 py-1.5 text-sm font-semibold text-navy-900">{f.k}</span>)}
            </div>
            <form onSubmit={submit} className="mt-8" role="search">
              <label htmlFor="hero-q" className="text-sm text-slate-300">Describe your idea or need in everyday words</label>
              <div className="mt-2 flex gap-2 rounded-xl bg-white p-1.5">
                <Search className="ml-2 mt-2.5 h-5 w-5 text-slate-400" aria-hidden />
                <input id="hero-q" value={q} onChange={(e) => setQ(e.target.value)} className="flex-1 bg-transparent px-1 text-navy-900 outline-none"
                  placeholder="e.g. I'm a student in Maharashtra with an agri-tech prototype and need field-testing funds" />
                <button className="rounded-lg bg-teal-600 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-700">Search</button>
              </div>
            </form>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link to={user ? "/dashboard" : "/register"} className="rounded-lg bg-teal-500 px-5 py-3 font-semibold text-navy-900 hover:bg-teal-400">Get started</Link>
              {!user && <Link to="/login" className="rounded-lg border border-white/30 px-5 py-3 font-semibold hover:bg-white/10">Log in</Link>}
              <Link to="/explore" className="rounded-lg px-5 py-3 font-semibold text-teal-300 hover:text-teal-200">Browse opportunities →</Link>
            </div>
            {stats && (
              <p className="mt-6 text-sm text-slate-300">
                {stats.schemes} verified listings · {stats.open_now} open now
                {stats.data_mode === "demo" && <span className="ml-2 rounded bg-amberx-100 px-2 py-0.5 text-xs font-semibold text-amberx-700">Demonstration data mode</span>}
              </p>
            )}
          </div>
          <div className="self-center">
            <p className="mb-3 text-sm font-semibold text-teal-300">Support at every stage – from idea to global expansion</p>
            {v ? <JourneyViz dark /> : null}
            <p className="mt-3 text-xs text-slate-400">Categories of support are indicative. Specific schemes vary by sector, location and year.</p>
          </div>
        </div>
      </section>

      <section className="page py-14">
        <p className="eyebrow">How it works</p>
        <h2 className="mt-2 text-3xl font-bold">Discover → Qualify → Apply → Grow</h2>
        <div className="mt-8 grid gap-4 md:grid-cols-4">
          {FLOW.map((f, i) => (
            <div key={f.k} className="rounded-xl border border-slate-200 bg-white p-5">
              <f.icon className="h-6 w-6 text-teal-600" aria-hidden />
              <p className="mt-3 text-xs font-semibold text-teal-700">0{i + 1}</p>
              <h3 className="font-semibold">{f.k}</h3>
              <p className="mt-1 text-sm text-slate-600">{f.t}</p>
            </div>
          ))}
        </div>
        <p className="mt-4 text-sm text-slate-500">StartupConnect guides you to the right door. Applications are always submitted on the official scheme portal.</p>
      </section>

      <section className="bg-white py-14">
        <div className="page py-0">
          <p className="eyebrow">Opportunities from</p>
          <h2 className="mt-2 text-3xl font-bold">One platform, many opportunities</h2>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            {[["National schemes", "Central ministries and national agencies", "national"], ["State schemes", "State startup and innovation policies", "state"],
              ["International", "Global funding bodies, challenges and accelerators", "international"]].map(([t, d, scope]) => (
              <Link key={t} to={`/explore?scope=${scope}`} className="rounded-xl border border-slate-200 p-5 hover:border-teal-400">
                <h3 className="font-semibold">{t}</h3><p className="mt-1 text-sm text-slate-600">{d}</p>
                {stats?.by_scope?.[scope] !== undefined && <p className="mt-2 text-sm font-semibold text-teal-700">{stats.by_scope[scope]} listings</p>}
              </Link>
            ))}
          </div>
          <div className="mt-6 flex flex-wrap gap-2">
            {(v?.categories || []).map((c) => (
              <Link key={c.code} to={`/explore?category=${c.code}`} className="rounded-full border border-slate-200 px-3 py-1.5 text-sm text-navy-700 hover:border-teal-400">{c.label}</Link>
            ))}
          </div>
        </div>
      </section>

      <section className="page py-14">
        <div className="grid gap-10 lg:grid-cols-2">
          <div>
            <p className="eyebrow">What makes StartupConnect different?</p>
            <h2 className="mt-2 text-3xl font-bold">An intelligent facilitator, not just a directory</h2>
            <ul className="mt-6 space-y-3">
              {BENEFITS.map(([t, d]) => (
                <li key={t} className="flex gap-3"><CheckCircle2 className="mt-0.5 h-5 w-5 text-teal-600" aria-hidden />
                  <div><p className="font-semibold">{t}</p><p className="text-sm text-slate-600">{d}</p></div></li>
              ))}
            </ul>
            <p className="mt-4 text-xs text-slate-500">These are proposed capabilities. Their benefit will be measured during the university pilot.</p>
          </div>
          <div className="space-y-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <ShieldCheck className="h-6 w-6 text-teal-600" aria-hidden />
              <h3 className="mt-2 font-semibold">How we ensure trust</h3>
              <p className="mt-1 text-sm text-slate-600">Collect → check official sources → verify details → publish → monitor changes → update or retire. Nothing is published until a reviewer approves it.</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <Sparkles className="h-6 w-6 text-teal-600" aria-hidden />
              <h3 className="mt-2 font-semibold">StartupConnect AI</h3>
              <p className="mt-1 text-sm text-slate-600">Ask questions in plain language. Answers cite official sources and never invent schemes. Eligibility is decided by transparent rules, not the AI.</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="font-semibold">Built for</h3>
              <p className="mt-1 text-sm text-slate-600">Students · Faculty and researchers · Entrepreneurs and founders · Universities and incubation centres</p>
            </div>
          </div>
        </div>
      </section>
      <section className="bg-navy-900 py-12 text-center text-white">
        <p className="mx-auto max-w-3xl px-4 font-display text-2xl">“An innovative idea should never fail simply because its creator did not know where to find the right support.”</p>
        <Link to={user ? "/dashboard" : "/register"} className="mt-6 inline-block rounded-lg bg-teal-500 px-6 py-3 font-semibold text-navy-900">Get started</Link>
      </section>
    </div>
  );
}
