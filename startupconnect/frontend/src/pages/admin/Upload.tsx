import { useState } from "react";
import { Button, Card, Checkbox, Field, Input, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { useFlash, useLoad } from "./common";

export default function Upload({ onQueued }: { onQueued: () => void }) {
  const sources = useLoad<any[]>("/api/admin/sources");
  const [file, setFile] = useState<File | null>(null);
  const [sourceId, setSourceId] = useState("");
  const [url, setUrl] = useState("");
  const [useLlm, setUseLlm] = useState(true);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<any>(null);
  const f = useFlash();
  const submit = async () => {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    if (sourceId) form.append("source_id", sourceId);
    if (url) form.append("source_url", url);
    form.append("use_llm", String(useLlm));
    setBusy(true);
    const r = await f.run(() => api("/api/admin/documents/upload", { form }), (r) => r.status === "unchanged" ? "This document is identical to one already stored (no new request)." : `Extracted and queued for review (request #${r.verification_request_id}).`);
    setBusy(false); setResult(r ?? null);
  };
  return (
    <Card className="max-w-2xl space-y-4 p-5 text-sm">
      {f.node}
      <p className="text-slate-600">Manual fallback for official guidelines that cannot be collected automatically (login walls, CAPTCHA, restrictive terms). The document is parsed, fields are extracted (rules first, then the AI model if available), each value is checked against a verbatim quote, and the result goes to the review queue. Nothing is published automatically.</p>
      <Field label="File (PDF, HTML, TXT, MD, JSON · max 15 MB)" htmlFor="up-file"><Input id="up-file" type="file" accept=".pdf,.html,.htm,.txt,.md,.json" onChange={(e) => setFile(e.target.files?.[0] || null)} /></Field>
      <Field label="Registered source (optional)" htmlFor="up-src"><Select id="up-src" value={sourceId} onChange={(e) => setSourceId(e.target.value)}><option value="">—</option>{sources.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
      <Field label="Official URL the document came from" htmlFor="up-url"><Input id="up-url" placeholder="https://" value={url} onChange={(e) => setUrl(e.target.value)} /></Field>
      <Checkbox id="up-llm" checked={useLlm} onChange={setUseLlm} label="Use the AI model to assist extraction (if available)" />
      <div className="flex gap-2"><Button onClick={submit} loading={busy} disabled={!file}>Upload and extract</Button>
        {result?.verification_request_id && <Button variant="outline" onClick={onQueued}>Open review queue</Button>}</div>
      {result && <pre className="max-h-64 overflow-auto rounded bg-slate-50 p-2 text-xs">{JSON.stringify(result, null, 2)}</pre>}
    </Card>
  );
}
