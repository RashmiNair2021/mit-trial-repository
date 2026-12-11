import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import { Badge, Button, Card, Empty, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate, titleCase } from "@/lib/format";
import { cn } from "@/lib/utils";

export default function Notifications() {
  const [items, setItems] = useState<any[] | null>(null);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const load = () => api<any[]>(`/api/notifications?unread_only=${unreadOnly}`).then(setItems);
  useEffect(() => { load(); }, [unreadOnly]); // eslint-disable-line
  const notify = () => window.dispatchEvent(new Event("sc-notifications"));
  const read = async (id: number) => { await api(`/api/notifications/${id}/read`, { method: "POST" }); load(); notify(); };
  const readAll = async () => { await api("/api/notifications/read-all", { method: "POST" }); load(); notify(); };
  return (
    <div className="page max-w-3xl">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div><p className="eyebrow">Notifications</p><h1 className="text-3xl font-bold">Alerts and updates</h1></div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => setUnreadOnly(!unreadOnly)}>{unreadOnly ? "Show all" : "Unread only"}</Button>
          <Button variant="outline" size="sm" onClick={readAll}><CheckCheck className="h-4 w-4" />Mark all read</Button>
          <Link to="/settings"><Button variant="ghost" size="sm">Preferences</Button></Link>
        </div>
      </div>
      {!items ? <Spinner /> : !items.length ? <div className="mt-6"><Empty title="You're all caught up">Deadline reminders, new matches and changes to saved opportunities appear here.</Empty></div> : (
        <Card className="mt-6 divide-y divide-slate-100">
          {items.map((n) => (
            <div key={n.id} className={cn("flex gap-3 px-5 py-4", !n.read && "bg-teal-50/50")}>
              <Bell className={cn("mt-0.5 h-4 w-4 shrink-0", n.read ? "text-slate-300" : "text-teal-600")} aria-hidden />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2"><p className="font-semibold">{n.title}</p><Badge tone="slate">{titleCase(n.kind)}</Badge></div>
                {n.body && <p className="mt-0.5 text-sm text-slate-600">{n.body}</p>}
                <p className="mt-1 text-xs text-slate-500">{fmtDate(n.created_at)}{n.email_status ? ` · email ${n.email_status}` : ""}</p>
                <div className="mt-1 flex gap-3 text-sm">
                  {(n.link || n.scheme_id) && <Link to={n.link || `/schemes/${n.scheme_id}`} onClick={() => !n.read && read(n.id)} className="font-semibold text-teal-700">View</Link>}
                  {!n.read && <button className="text-slate-500 hover:text-navy-900" onClick={() => read(n.id)}>Mark as read</button>}
                </div>
              </div>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
