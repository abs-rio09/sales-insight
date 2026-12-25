"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { FailureNote, LoadingNote, Panel } from "@/components/dashboard/feedback";
import { Button } from "@/components/ui/button";
import { ApiFailure, apiJson, asFailure, useApi } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useSignedIn } from "@/lib/session";

/** Convenience only: the API enforces identity and ownership on every request. */
export function DashboardGate({ children }: { children: React.ReactNode }) {
  const { locale, t } = useI18n();
  const signedIn = useSignedIn();
  useEffect(() => {
    const previous = document.documentElement.lang;
    document.documentElement.lang = locale;
    return () => {
      document.documentElement.lang = previous;
    };
  }, [locale]);
  if (!signedIn) {
    return (
      <Panel title={t("signInNeeded")}>
        <p>{t("signInHint")}</p>
        <Link href="/login" className="font-semibold text-primary underline">{t("signIn")}</Link>
      </Panel>
    );
  }
  return <WorkspaceGate>{children}</WorkspaceGate>;
}

function WorkspaceGate({ children }: { children: React.ReactNode }) {
  const { data, failure, loading, reload } = useApi<{ workspace_id: string }>("/v1/workspace");
  if (data) return children;
  if (loading) return <LoadingNote />;
  if (failure?.status === 404) return <CreateWorkspace onCreated={reload} />;
  return <FailureNote failure={failure ?? new ApiFailure("NETWORK")} onRetry={reload} />;
}

function CreateWorkspace({ onCreated }: { onCreated: () => void }) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<ApiFailure | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name") ?? "").trim();
    if (!name || busy) return;
    setBusy(true);
    setFailure(null);
    try {
      await apiJson("/v1/workspace/onboard", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
      onCreated();
    } catch (cause) {
      setFailure(asFailure(cause));
      setBusy(false);
    }
  }

  return (
    <Panel title={t("workspaceTitle")}>
      <p>{t("workspaceHint")}</p>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <label className="block grow">
          {t("shopName")}
          <input name="name" required maxLength={200} className="mt-1 block w-full rounded border border-border p-2" />
        </label>
        <Button type="submit" disabled={busy}>{busy ? t("loading") : t("createShop")}</Button>
      </form>
      {failure ? <FailureNote failure={failure} /> : null}
    </Panel>
  );
}
