import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./api";

export type Opt = { code: string; label: string };
export type Vocab = {
  applicant_types: Opt[]; sectors: Opt[]; support_types: Opt[]; funding_types: Opt[]; categories: Opt[];
  documents: Opt[]; states: string[]; tracker_statuses: string[]; disclaimer: string; data_mode: string;
  institutions: { id: number; name: string }[];
  stages: { code: string; label: string; order: number; trl_min: number; trl_max: number; support: string[]; description: string }[];
  facts: { code: string; label: string; type: string; question: string; options: string[] | null }[];
};
const VocabCtx = createContext<Vocab | null>(null);

export function VocabProvider({ children }: { children: ReactNode }) {
  const [v, setV] = useState<Vocab | null>(null);
  useEffect(() => { api<Vocab>("/api/meta/vocab").then(setV).catch(() => setV(null)); }, []);
  return <VocabCtx.Provider value={v}>{children}</VocabCtx.Provider>;
}
export const useVocab = () => useContext(VocabCtx);
export function labelOf(list: Opt[] | undefined, code: string | null | undefined): string {
  if (!code) return "";
  return list?.find((o) => o.code === code)?.label ?? code.replace(/_/g, " ");
}
