"use client";

import { Button } from "@/components/ui/button";
import type { ApiFailure } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorKey } from "@/lib/messages";

export function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="min-w-0 space-y-4 rounded-xl border border-border bg-white p-5">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function LoadingNote() {
  const { t } = useI18n();
  return <p role="status" className="rounded-xl border border-border bg-white p-5">{t("loading")}</p>;
}

export function FailureNote({ failure, onRetry }: { failure: ApiFailure; onRetry?: () => void }) {
  const { t } = useI18n();
  return (
    <div role="alert" className="space-y-3 rounded-xl border border-[#b42318] bg-white p-5">
      <p>{t(errorKey(failure.code))}</p>
      {onRetry ? <Button variant="outline" onClick={onRetry}>{t("retry")}</Button> : null}
    </div>
  );
}
