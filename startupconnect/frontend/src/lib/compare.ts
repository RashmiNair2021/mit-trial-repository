// Compare tray (max 4) persisted in localStorage.
const KEY = "sc_compare";
export const MAX_COMPARE = 4;
export function getCompare(): number[] {
  try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; }
}
export function toggleCompare(id: number): { ids: number[]; error?: string } {
  const ids = getCompare();
  if (ids.includes(id)) { const n = ids.filter((x) => x !== id); localStorage.setItem(KEY, JSON.stringify(n)); emit(); return { ids: n }; }
  if (ids.length >= MAX_COMPARE) return { ids, error: `You can compare up to ${MAX_COMPARE} opportunities.` };
  const n = [...ids, id]; localStorage.setItem(KEY, JSON.stringify(n)); emit(); return { ids: n };
}
export function clearCompare() { localStorage.setItem(KEY, "[]"); emit(); }
function emit() { window.dispatchEvent(new Event("sc-compare")); }
