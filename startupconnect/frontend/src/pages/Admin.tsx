import { useState } from "react";
import { Tabs } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import Overview from "./admin/Overview";
import Schemes from "./admin/Schemes";
import Review from "./admin/Review";
import Sources from "./admin/Sources";
import Upload from "./admin/Upload";
import RuleTester from "./admin/RuleTester";
import { Changes, Expired, Logs, Outbox } from "./admin/Monitoring";
import { Audit, Users, Weights } from "./admin/People";

export default function Admin() {
  const { can } = useAuth();
  const tabs = [
    { value: "overview", label: "Overview", show: true },
    { value: "review", label: "Review queue", show: can("schemes.verify") },
    { value: "schemes", label: "Schemes", show: can("schemes.manage") },
    { value: "sources", label: "Sources", show: can("sources.manage") },
    { value: "upload", label: "Upload", show: can("ingestion.run") },
    { value: "changes", label: "Changes", show: can("schemes.verify") },
    { value: "expired", label: "Expired / stale", show: can("schemes.verify") },
    { value: "rules", label: "Rule tester", show: can("schemes.manage") },
    { value: "logs", label: "Ingestion logs", show: can("ingestion.run") },
    { value: "users", label: "Users", show: can("users.manage") },
    { value: "audit", label: "Audit log", show: can("audit.read") },
    { value: "weights", label: "Ranking weights", show: can("settings.manage") },
    { value: "outbox", label: "Email outbox", show: can("users.manage") },
  ].filter((t) => t.show);
  const [tab, setTab] = useState("overview");
  const canVerify = can("schemes.verify");
  return (
    <div className="page">
      <p className="eyebrow">Administration</p>
      <h1 className="text-3xl font-bold">Data quality and operations</h1>
      <div className="mt-4 overflow-x-auto"><Tabs tabs={tabs} value={tab} onChange={setTab} /></div>
      <div className="mt-6">
        {tab === "overview" && <Overview canSystem={can("analytics.system")} />}
        {tab === "review" && <Review />}
        {tab === "schemes" && <Schemes canVerify={canVerify} />}
        {tab === "sources" && <Sources />}
        {tab === "upload" && <Upload onQueued={() => setTab("review")} />}
        {tab === "changes" && <Changes />}
        {tab === "expired" && <Expired canVerify={canVerify} />}
        {tab === "rules" && <RuleTester />}
        {tab === "logs" && <Logs />}
        {tab === "users" && <Users />}
        {tab === "audit" && <Audit />}
        {tab === "weights" && <Weights />}
        {tab === "outbox" && <Outbox />}
      </div>
    </div>
  );
}
