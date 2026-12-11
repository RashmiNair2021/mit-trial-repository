import { useEffect, useState, type ReactNode } from "react";
import { Alert, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

/** Load a JSON endpoint with reload support. */
export function useLoad<T = any>(path: string | null, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!path) return;
    setErr(null);
    api<T>(path).then(setData).catch((e) => setErr(e.message));
  }, [path, n, ...deps]); // eslint-disable-line
  return { data, err, reload: () => setN((x) => x + 1), setData };
}

export function Loadable({ err, data, children }: { err: string | null; data: unknown; children: () => ReactNode }) {
  if (err) return <Alert tone="error">{err}</Alert>;
  if (data === null || data === undefined) return <Spinner />;
  return <>{children()}</>;
}

export function Json({ value }: { value: unknown }) {
  return <pre className="max-h-80 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{JSON.stringify(value, null, 2)}</pre>;
}

export const Th = ({ children }: { children?: ReactNode }) => <th className="px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">{children}</th>;
export const Td = ({ children, className = "" }: { children?: ReactNode; className?: string }) => <td className={`px-3 py-2 align-top ${className}`}>{children}</td>;
export function Table({ head, children }: { head: ReactNode; children: ReactNode }) {
  return <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white"><table className="w-full text-sm"><thead className="bg-slate-50"><tr>{head}</tr></thead><tbody className="divide-y divide-slate-100">{children}</tbody></table></div>;
}

export function useFlash() {
  const [msg, setMsg] = useState<{ t: "success" | "error"; m: string } | null>(null);
  const run = async (fn: () => Promise<unknown>, ok: string | ((r: any) => string)) => {
    setMsg(null);
    try { const r = await fn(); setMsg({ t: "success", m: typeof ok === "string" ? ok : ok(r) }); return r; }
    catch (e) { setMsg({ t: "error", m: (e as Error).message }); return undefined; }
  };
  const node = msg && <div className="mb-3"><Alert tone={msg.t} onClose={() => setMsg(null)}>{msg.m}</Alert></div>;
  return { run, node, setMsg };
}
