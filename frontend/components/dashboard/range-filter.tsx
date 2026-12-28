"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import type { SalesOverview } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { MessageKey } from "@/lib/messages";
import { isValidCustomRange, setSalesRange, useSalesRange } from "@/lib/sales-range";
import { cn } from "@/lib/utils";

const presets: { name: "7d" | "30d" | "90d" | "all"; label: MessageKey }[] = [
  { name: "7d", label: "range7d" },
  { name: "30d", label: "range30d" },
  { name: "90d", label: "range90d" },
  { name: "all", label: "rangeAll" },
];

export function RangeFilter({ shown }: { shown?: SalesOverview["range"] }) {
  const { t, format } = useI18n();
  const range = useSalesRange();
  const [open, setOpen] = useState(range.name === "custom");
  const [invalid, setInvalid] = useState(false);

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const start = String(values.get("start") ?? "");
    const end = String(values.get("end") ?? "");
    const valid = isValidCustomRange(start, end);
    setInvalid(!valid);
    if (valid) setSalesRange({ name: "custom", start, end });
  }

  const choice = (active: boolean) =>
    cn("min-h-11 rounded-lg border border-border bg-white px-3 text-sm font-semibold", active && "border-primary bg-muted text-primary");
  return (
    <div className="space-y-3">
      <div role="group" aria-label={t("range")} className="flex flex-wrap gap-2">
        {presets.map((preset) => (
          <button
            key={preset.name}
            type="button"
            aria-pressed={!open && range.name === preset.name}
            className={choice(!open && range.name === preset.name)}
            onClick={() => {
              setOpen(false);
              setInvalid(false);
              setSalesRange({ name: preset.name });
            }}
          >
            {t(preset.label)}
          </button>
        ))}
        <button type="button" aria-pressed={open} aria-expanded={open} className={choice(open)} onClick={() => setOpen(true)}>
          {t("rangeCustom")}
        </button>
      </div>
      {open ? (
        <form onSubmit={apply} className="flex flex-wrap items-end gap-3">
          <label className="text-sm">
            {t("from")}
            <input type="date" name="start" required defaultValue={range.name === "custom" ? range.start : undefined} className="mt-1 block min-h-11 rounded border border-border bg-white px-2" />
          </label>
          <label className="text-sm">
            {t("to")}
            <input type="date" name="end" required defaultValue={range.name === "custom" ? range.end : undefined} className="mt-1 block min-h-11 rounded border border-border bg-white px-2" />
          </label>
          <Button type="submit">{t("apply")}</Button>
        </form>
      ) : null}
      {invalid ? <p role="alert" className="text-sm text-[#b42318]">{t("rangeInvalid")}</p> : null}
      {shown?.start_date && shown.end_date ? (
        <p className="text-sm">{t("showing", { from: format.day(shown.start_date), to: format.day(shown.end_date) })}</p>
      ) : null}
    </div>
  );
}
