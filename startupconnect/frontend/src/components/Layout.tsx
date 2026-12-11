import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Bell, Menu, X } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";
import { getCompare } from "@/lib/compare";
import { cn } from "@/lib/utils";
import { Spinner } from "./ui";

export function Logo({ light }: { light?: boolean }) {
  return (
    <Link to="/" className="flex items-center gap-2" aria-label="StartupConnect home">
      <svg viewBox="0 0 32 32" className="h-8 w-8" aria-hidden><rect width="32" height="32" rx="8" fill={light ? "#ffffff1a" : "#0c1d33"} />
        <circle cx="10" cy="22" r="4" fill="#2fb9aa" /><circle cx="22" cy="10" r="4" fill="#2fb9aa" />
        <path d="M12.5 19.5l7-7" stroke="#5fd0c3" strokeWidth="2" strokeDasharray="2 2" /></svg>
      <span className={cn("font-display text-lg font-bold", light ? "text-white" : "text-navy-900")}>StartupConnect</span>
    </Link>
  );
}

const NAV = [
  { to: "/dashboard", label: "Dashboard" }, { to: "/explore", label: "Explore" }, { to: "/assistant", label: "AI Assistant" },
  { to: "/calendar", label: "Calendar" }, { to: "/tracker", label: "Tracker" }, { to: "/compare", label: "Compare" },
];

export function AppLayout() {
  const { user, logout, can } = useAuth();
  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const [cmp, setCmp] = useState(getCompare().length);
  const loc = useLocation();
  const nav = useNavigate();
  useEffect(() => { setOpen(false); }, [loc.pathname]);
  useEffect(() => {
    if (!user) return;
    const h = () => api<any[]>("/api/notifications?unread_only=true&limit=99").then((n) => setUnread(n.length)).catch(() => {});
    h();
    window.addEventListener("sc-notifications", h);
    return () => window.removeEventListener("sc-notifications", h);
  }, [user, loc.pathname]);
  useEffect(() => { const h = () => setCmp(getCompare().length); window.addEventListener("sc-compare", h); return () => window.removeEventListener("sc-compare", h); }, []);
  const items = [...NAV, ...(can("analytics.institution") ? [{ to: "/institution", label: "Institution" }] : []),
    ...(can("schemes.manage") ? [{ to: "/admin", label: "Admin" }] : [])];
  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2">Skip to content</a>
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4 sm:px-6 lg:px-8">
          <Logo />
          <nav className="ml-4 hidden flex-1 items-center gap-0.5 xl:flex" aria-label="Main">
            {user && items.map((i) => (
              <NavLink key={i.to} to={i.to} className={({ isActive }) => cn("whitespace-nowrap rounded-md px-2.5 py-2 text-sm font-medium", isActive ? "bg-navy-50 text-navy-900" : "text-slate-600 hover:text-navy-900")}>
                {i.label}{i.to === "/compare" && cmp > 0 && <span className="ml-1 rounded-full bg-teal-600 px-1.5 text-xs text-white">{cmp}</span>}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            {user ? (
              <>
                <Link to="/notifications" className="relative rounded-md p-2 text-slate-600 hover:bg-slate-100" aria-label={`Notifications (${unread} unread)`}>
                  <Bell className="h-5 w-5" />
                  {unread > 0 && <span className="absolute -right-0.5 -top-0.5 rounded-full bg-teal-600 px-1.5 text-[10px] font-bold text-white">{unread}</span>}
                </Link>
                <Link to="/profile" className="hidden rounded-md px-3 py-2 text-sm text-slate-600 hover:bg-slate-100 sm:block">{user.full_name.split(" ")[0] || "Profile"}</Link>
                <Link to="/settings" className="hidden rounded-md px-3 py-2 text-sm text-slate-600 hover:bg-slate-100 sm:block">Settings</Link>
                <button onClick={() => { logout(); nav("/"); }} className="hidden rounded-md px-3 py-2 text-sm text-slate-600 hover:bg-slate-100 sm:block whitespace-nowrap">Sign out</button>
              </>
            ) : (
              <>
                <Link to="/login" className="rounded-md px-3 py-2 text-sm font-medium text-navy-800">Log in</Link>
                <Link to="/register" className="rounded-lg bg-teal-600 px-4 py-2 text-sm font-semibold text-white">Get started</Link>
              </>
            )}
            {user && <button className="rounded-md p-2 xl:hidden" onClick={() => setOpen(!open)} aria-label="Menu" aria-expanded={open}>{open ? <X /> : <Menu />}</button>}
          </div>
        </div>
        {open && user && (
          <nav className="border-t bg-white px-4 py-2 xl:hidden" aria-label="Mobile">
            {[...items, { to: "/profile", label: "Profile" }, { to: "/settings", label: "Settings" }].map((i) => (
              <NavLink key={i.to} to={i.to} className="block rounded-md px-3 py-2 text-sm text-navy-800 hover:bg-slate-100">{i.label}</NavLink>
            ))}
            <button onClick={() => { logout(); nav("/"); }} className="block w-full rounded-md px-3 py-2 text-left text-sm">Sign out</button>
          </nav>
        )}
      </header>
      <main id="main" className="flex-1"><Outlet /></main>
      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-6 text-xs text-slate-500 sm:px-6 lg:px-8">
          <p>StartupConnect guides you to the right door. Applications are always submitted on the official scheme portal.</p>
          <p className="mt-1">StartupConnect provides preliminary eligibility guidance. The respective funding authority makes the final eligibility and funding decision.</p>
        </div>
      </footer>
    </div>
  );
}

export function RequireAuth({ children, perm }: { children: ReactNode; perm?: string }) {
  const { user, loading, can } = useAuth();
  const loc = useLocation();
  if (loading) return <div className="page"><Spinner /></div>;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />;
  if (perm && !can(perm)) return <div className="page"><p className="rounded-lg bg-red-50 p-4 text-red-700">You do not have access to this page.</p></div>;
  return <>{children}</>;
}
