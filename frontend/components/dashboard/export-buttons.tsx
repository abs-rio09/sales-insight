"use client";

import { useState } from "react";
import { FailureNote } from "@/components/dashboard/feedback";
import { Button } from "@/components/ui/button";
import { apiFetch, asFailure, type ApiFailure, type SalesOverview } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { MessageKey } from "@/lib/messages";
import { rangeQuery, useSalesRange } from "@/lib/sales-range";

const choices: { kind: "report" | "sales"; format: "csv" | "json"; label: MessageKey }[] = [
  { kind: "report", format: "csv", label: "reportCsv" },
  { kind: "report", format: "json", label: "reportJson" },
  { kind: "sales", format: "csv", label: "rowsCsv" },
  { kind: "sales", format: "json", label: "rowsJson" },
];

/** The request needs a bearer token, so a plain link cannot download the file. */
export function ExportButtons({ shown }: { shown: SalesOverview["range"] }) {
  const { t } = useI18n();
  const range = useSalesRange();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<ApiFailure | null>(null);

  async function download(kind: "report" | "sales", format: "csv" | "json") {
    if (busy) return;
    setBusy(true);
    setFailure(null);
    try {
      const response = await apiFetch(`/v1/exports/${kind}?format=${format}&${rangeQuery(range)}`);
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `${kind}-${shown.start_date}-to-${shown.end_date}.${format}`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
    } catch (cause) {
      setFailure(asFailure(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <div role="group" aria-label={t("exportTitle")} className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-semibold">{t("exportTitle")}</span>
        {choices.map((choice) => (
          <Button key={choice.label} variant="outline" disabled={busy} onClick={() => void download(choice.kind, choice.format)}>
            {t(choice.label)}
          </Button>
        ))}
      </div>
      {failure ? <FailureNote failure={failure} /> : null}
    </div>
  );
}
