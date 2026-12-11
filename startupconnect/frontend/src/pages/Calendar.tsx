import { useCallback, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import FullCalendar from "@fullcalendar/react";
import dayGridPlugin from "@fullcalendar/daygrid";
import timeGridPlugin from "@fullcalendar/timegrid";
import interactionPlugin from "@fullcalendar/interaction";
import type { EventInput, EventSourceFuncArg } from "@fullcalendar/core";
import { Download } from "lucide-react";
import { Alert, Button, Card, Select } from "@/components/ui";
import { api, download, qs } from "@/lib/api";

const COLORS: Record<string, string> = { deadline: "#dc2626", opening: "#0d9488", reminder: "#d97706" };

export default function CalendarPage() {
  const nav = useNavigate();
  const [scope, setScope] = useState<"saved" | "all">("saved");
  const [types, setTypes] = useState<Record<string, boolean>>({ deadline: true, opening: true, reminder: true });
  const [err, setErr] = useState<string | null>(null);
  const [list, setList] = useState<any[]>([]);
  const ref = useRef<FullCalendar>(null);

  const fetchEvents = useCallback((info: EventSourceFuncArg, ok: (e: EventInput[]) => void, fail: (e: Error) => void) => {
    const start = info.startStr.slice(0, 10), end = info.endStr.slice(0, 10);
    api<any[]>(`/api/calendar/events${qs({ start, end, scope })}`).then((evs) => {
      const shown = evs.filter((e) => types[e.type]);
      setList(shown);
      ok(shown.map((e) => ({ id: e.id, title: e.title + (e.is_demo ? " (demo)" : ""), start: e.date, allDay: true,
        backgroundColor: COLORS[e.type], borderColor: COLORS[e.type], extendedProps: e })));
    }).catch((e) => { setErr(e.message); fail(e); });
  }, [scope, types]);

  return (
    <div className="page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><p className="eyebrow">Deadline calendar</p><h1 className="text-3xl font-bold">Deadlines and reminders</h1></div>
        <div className="flex flex-wrap items-center gap-2">
          <Select aria-label="Which opportunities" value={scope} onChange={(e) => setScope(e.target.value as "saved" | "all")} className="w-48">
            <option value="saved">My saved opportunities</option><option value="all">All verified opportunities</option>
          </Select>
          <Button variant="outline" onClick={() => download(`/api/calendar/export.ics?scope=${scope}`, "startupconnect-deadlines.ics")}><Download className="h-4 w-4" />Export .ics</Button>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-4 text-sm">
        {Object.keys(COLORS).map((t) => (
          <label key={t} className="flex items-center gap-1.5">
            <input type="checkbox" className="accent-teal-600" checked={types[t]} onChange={() => setTypes({ ...types, [t]: !types[t] })} />
            <span className="inline-block h-3 w-3 rounded-sm" style={{ background: COLORS[t] }} />{t === "opening" ? "Window opens" : t[0].toUpperCase() + t.slice(1) + "s"}
          </label>
        ))}
      </div>
      {err && <div className="mt-3"><Alert tone="error" onClose={() => setErr(null)}>{err}</Alert></div>}
      <Card className="mt-4 p-4">
        <FullCalendar key={`${scope}-${JSON.stringify(types)}`} ref={ref} plugins={[dayGridPlugin, timeGridPlugin, interactionPlugin]} initialView="dayGridMonth"
          headerToolbar={{ left: "prev,next today", center: "title", right: "dayGridMonth,dayGridWeek" }}
          buttonText={{ month: "Month", week: "Week", today: "Today" }} height="auto" events={fetchEvents}
          eventClick={(i) => { const id = i.event.extendedProps.scheme_id; if (id) nav(`/schemes/${id}`); }} />
      </Card>
      <Card className="mt-6">
        <h2 className="border-b border-slate-100 px-5 py-3 text-base font-semibold">Agenda for this view</h2>
        <ul className="divide-y divide-slate-100 text-sm">
          {list.map((e) => <li key={e.id} className="flex items-center gap-3 px-5 py-2"><span className="w-24 text-slate-500">{e.date}</span>
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: COLORS[e.type] }} />
            <button className="text-left hover:text-teal-700" onClick={() => nav(`/schemes/${e.scheme_id}`)}>{e.title}</button></li>)}
          {!list.length && <li className="px-5 py-4 text-slate-500">No events in this period. Save opportunities to see their deadlines here.</li>}
        </ul>
      </Card>
    </div>
  );
}
