export function money(v: number | null | undefined, currency?: string | null): string {
  if (v === null || v === undefined) return "Not stated";
  if (!currency || currency === "INR") {
    if (v >= 1e7) return `₹${+(v / 1e7).toFixed(2)} crore`;
    if (v >= 1e5) return `₹${+(v / 1e5).toFixed(2)} lakh`;
    return `₹${v.toLocaleString("en-IN")}`;
  }
  return `${currency} ${v.toLocaleString("en-US")}`;
}
export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso.length === 10 ? iso + "T00:00:00" : iso);
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}
export function daysLeft(iso: string | null | undefined): number | null {
  if (!iso) return null;
  const d = new Date(iso + "T00:00:00").getTime();
  const t = new Date(); t.setHours(0, 0, 0, 0);
  return Math.round((d - t.getTime()) / 86400000);
}
export function deadlineText(s: { application_status: string; closes_at: string | null; opens_at?: string | null }): string {
  if (s.application_status === "rolling") return "Rolling applications";
  if (s.application_status === "upcoming") return `Opens ${fmtDate(s.opens_at)}`;
  if (s.application_status === "closed") return "Closed";
  if (s.closes_at) {
    const d = daysLeft(s.closes_at);
    return `Closes ${fmtDate(s.closes_at)}${d !== null && d >= 0 ? ` · ${d} day${d === 1 ? "" : "s"} left` : ""}`;
  }
  return "Deadline not confirmed";
}
export const titleCase = (s: string) => s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
