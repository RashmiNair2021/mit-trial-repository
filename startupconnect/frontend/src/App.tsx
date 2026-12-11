import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { AppLayout, RequireAuth } from "./components/Layout";
import { Spinner } from "./components/ui";
import Landing from "./pages/Landing";
import { ForgotPassword, Login, Register, ResetPassword, VerifyEmail } from "./pages/Auth";

const Onboarding = lazy(() => import("./pages/Onboarding"));
const Profile = lazy(() => import("./pages/Profile"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Explore = lazy(() => import("./pages/Explore"));
const SchemeDetail = lazy(() => import("./pages/SchemeDetail"));
const Compare = lazy(() => import("./pages/Compare"));
const Assistant = lazy(() => import("./pages/Assistant"));
const CalendarPage = lazy(() => import("./pages/Calendar"));
const Tracker = lazy(() => import("./pages/Tracker"));
const Notifications = lazy(() => import("./pages/Notifications"));
const Settings = lazy(() => import("./pages/Settings"));
const Institution = lazy(() => import("./pages/Institution"));
const Admin = lazy(() => import("./pages/Admin"));

const A = ({ el, perm }: { el: JSX.Element; perm?: string }) => <RequireAuth perm={perm}>{el}</RequireAuth>;

export default function App() {
  return (
    <Suspense fallback={<div className="page"><Spinner /></div>}>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route path="/explore" element={<Explore />} />
          <Route path="/schemes/:id" element={<SchemeDetail />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/onboarding" element={<A el={<Onboarding />} />} />
          <Route path="/profile" element={<A el={<Profile />} />} />
          <Route path="/dashboard" element={<A el={<Dashboard />} />} />
          <Route path="/assistant" element={<A el={<Assistant />} />} />
          <Route path="/calendar" element={<A el={<CalendarPage />} />} />
          <Route path="/tracker" element={<A el={<Tracker />} />} />
          <Route path="/notifications" element={<A el={<Notifications />} />} />
          <Route path="/settings" element={<A el={<Settings />} />} />
          <Route path="/institution" element={<A el={<Institution />} perm="analytics.institution" />} />
          <Route path="/admin" element={<A el={<Admin />} perm="schemes.manage" />} />
          <Route path="*" element={<div className="page"><h1 className="text-2xl font-bold">Page not found</h1></div>} />
        </Route>
      </Routes>
    </Suspense>
  );
}
