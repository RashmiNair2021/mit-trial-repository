import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

// Single-series magnitude bars: one hue (teal-600), thin rounded marks, recessive grid,
// hover tooltip, and a table view so values never depend on reading the chart.
const HUE = "#0d9488";
type Row = { label: string; count: number | null };

export function BarList({ title, rows, unit = "", note }: { title: string; rows: Row[]; unit?: string; note?: string }) {
  const [table, setTable] = useState(false);
  const plotted = rows.filter((r) => r.count !== null);
  const suppressed = rows.length - plotted.length;
  return (
    <figure className="rounded-xl border border-slate-200 bg-white p-4">
      <figcaption className="mb-2 flex items-center justify-between">
        <span className="font-semibold text-navy-900">{title}</span>
        <button className="text-xs text-teal-700 underline" onClick={() => setTable(!table)}>{table ? "Show chart" : "Show table"}</button>
      </figcaption>
      {table || !plotted.length ? (
        <table className="w-full text-sm">
          <thead><tr className="text-left text-xs text-slate-500"><th className="py-1">Group</th><th className="py-1 text-right">Count{unit}</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.label} className="border-t border-slate-100"><td className="py-1">{r.label}</td>
            <td className="py-1 text-right tabular-nums">{r.count === null ? <span className="text-slate-400">suppressed</span> : r.count}</td></tr>)}
            {!rows.length && <tr><td colSpan={2} className="py-2 text-slate-500">No data yet.</td></tr>}</tbody>
        </table>
      ) : (
        <div style={{ height: Math.max(120, plotted.length * 30 + 30) }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={plotted} layout="vertical" margin={{ left: 8, right: 24, top: 4, bottom: 4 }} barCategoryGap={6}>
              <CartesianGrid horizontal={false} stroke="#e2e8f0" />
              <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="label" width={150} tick={{ fontSize: 12, fill: "#334155" }} axisLine={false} tickLine={false} />
              <Tooltip cursor={{ fill: "#f1f5f9" }} formatter={(v: number) => [`${v}${unit}`, "Count"]} contentStyle={{ fontSize: 12, borderRadius: 8 }} />
              <Bar dataKey="count" fill={HUE} radius={[0, 4, 4, 0]} maxBarSize={18} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {(suppressed > 0 || note) && <p className="mt-1 text-xs text-slate-500">{suppressed > 0 ? `${suppressed} group(s) hidden to protect individuals. ` : ""}{note}</p>}
    </figure>
  );
}
