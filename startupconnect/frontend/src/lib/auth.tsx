import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, tokenStore } from "./api";

export type User = {
  id: number; email: string; full_name: string; role: string; permissions: string[]; email_verified: boolean;
  institution: { id: number; name: string } | null; active_project_id: number | null; is_demo: boolean;
  onboarding_completed: boolean;
  consent: { privacy_at: string | null; version: string | null; external_llm: boolean; institution_analytics: boolean };
};

type Ctx = {
  user: User | null; loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (body: Record<string, unknown>) => Promise<User>;
  logout: () => void; refresh: () => Promise<void>; can: (perm: string) => boolean;
};
const AuthCtx = createContext<Ctx>(null as unknown as Ctx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const refresh = useCallback(async () => {
    if (!tokenStore.get()) { setUser(null); return; }
    try { setUser(await api<User>("/api/auth/me")); } catch (e) {
      // Only an invalid/expired session logs the user out; rate limits or network blips keep the session.
      if (e instanceof ApiError && e.status === 401) { tokenStore.clear(); setUser(null); }
    }
  }, []);
  useEffect(() => { refresh().finally(() => setLoading(false)); }, [refresh]);
  const login = async (email: string, password: string) => {
    const r = await api<{ access_token: string; user: User }>("/api/auth/login", { body: { email, password } });
    tokenStore.set(r.access_token); setUser(r.user); return r.user;
  };
  const register = async (body: Record<string, unknown>) => {
    const r = await api<{ access_token: string; user: User }>("/api/auth/register", { body });
    tokenStore.set(r.access_token); setUser(r.user); return r.user;
  };
  const logout = () => { tokenStore.clear(); setUser(null); };
  const can = (perm: string) => !!user?.permissions.includes(perm);
  return <AuthCtx.Provider value={{ user, loading, login, register, logout, refresh, can }}>{children}</AuthCtx.Provider>;
}
export const useAuth = () => useContext(AuthCtx);
