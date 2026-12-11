"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
const allowed = new Set(["http://127.0.0.1:8000", "http://localhost:8000"]);
export function HealthStatus() {
  const [status, setStatus] = useState("Not checked");
  const [busy, setBusy] = useState(false);
  async function check() {
    const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
    if (!allowed.has(base)) { setStatus("Only the documented local backend is supported."); return; }
    setBusy(true); setStatus("Checking local service…");
    try {
      const response = await fetch(`${base}/health`, { cache:"no-store", credentials:"omit", signal:AbortSignal.timeout(4000), redirect:"error" });
      const data: unknown = await response.json();
      const valid = response.ok && typeof data === "object" && data !== null && "status" in data && data.status === "ok";
      setStatus(valid ? "Backend reachable. Business features are not ready." : "Unexpected backend response.");
    } catch { setStatus("Backend unavailable. Start the local FastAPI service."); }
    finally { setBusy(false); }
  }
  return <section className="rounded-xl border border-border bg-white p-5"><h2 className="font-semibold">Local service check</h2><p className="my-3 text-sm" role="status" aria-live="polite">{status}</p><Button disabled={busy} onClick={check}>Check backend</Button></section>;
}
