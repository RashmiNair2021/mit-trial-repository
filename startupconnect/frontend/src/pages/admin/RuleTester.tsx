import { useState } from "react";
import { Button, Card, Field, Textarea } from "@/components/ui";
import { EligibilityPanel } from "@/components/domain";
import { api } from "@/lib/api";
import { Json } from "./common";

const SAMPLE_RULES = [
  { rule_key: "applicant", label: "Applicant is a student or faculty member", mandatory: true, kind: "eligibility",
    expression: { fact: "applicant_type", op: "in", value: ["student", "faculty"] } },
  { rule_key: "stage", label: "Innovation is at PoC or prototype stage", mandatory: true, kind: "eligibility",
    expression: { any: [{ fact: "stage", op: "eq", value: "poc" }, { fact: "stage", op: "eq", value: "prototype" }] } },
  { rule_key: "no_prior_grant", label: "Has not received a government grant for this project", mandatory: true, kind: "exclusion",
    expression: { fact: "previous_govt_grant", op: "is_true" } },
];
const SAMPLE_FACTS = { applicant_type: "student", stage: "prototype", previous_govt_grant: null };

export default function RuleTester() {
  const [rules, setRules] = useState(JSON.stringify(SAMPLE_RULES, null, 2));
  const [facts, setFacts] = useState(JSON.stringify(SAMPLE_FACTS, null, 2));
  const [out, setOut] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const test = async () => {
    setErr(null);
    try { setOut(await api("/api/admin/rules/test", { body: { rules: JSON.parse(rules), facts: JSON.parse(facts) } })); }
    catch (e) { setErr((e as Error).message); }
  };
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <div className="space-y-3">
        <p className="text-sm text-slate-600">Operators: eq, ne, in, not_in, intersects, gte, gt, lte, lt, between, is_true, is_false, date_before, date_after. Combine with all / any / not. Kind “exclusion” means the applicant is excluded when the expression is true. Missing facts evaluate to unknown, never to false.</p>
        <Field label="Rules (JSON)" htmlFor="rt-rules"><Textarea id="rt-rules" rows={16} className="font-mono text-xs" value={rules} onChange={(e) => setRules(e.target.value)} /></Field>
        <Field label="Sample applicant facts (JSON)" htmlFor="rt-facts"><Textarea id="rt-facts" rows={6} className="font-mono text-xs" value={facts} onChange={(e) => setFacts(e.target.value)} /></Field>
        <Button onClick={test}>Validate and evaluate</Button>
        {err && <p className="text-sm text-red-700">{err}</p>}
      </div>
      <div>{out && (out.valid ? (
        <Card className="space-y-3 p-4">
          {out.conflicts.length > 0 && <ul className="rounded bg-red-50 p-2 text-sm text-red-700">{out.conflicts.map((c: string) => <li key={c}>⚠ {c}</li>)}</ul>}
          <EligibilityPanel a={out.assessment} />
        </Card>
      ) : <div><p className="mb-2 text-sm font-semibold text-red-700">Invalid rules</p><Json value={out.errors} /></div>)}</div>
    </div>
  );
}
