"use client";

import { useRef, useState, type FormEvent } from "react";
import { FailureNote, LoadingNote, Panel } from "@/components/dashboard/feedback";
import { Button } from "@/components/ui/button";
import {
  apiFetch, ApiFailure, apiJson, asFailure, useApi, type ImportDetail, type ImportPage, type ImportSummary,
} from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { issueKey, type MessageKey } from "@/lib/messages";

const MAX_BYTES = 5 * 1024 * 1024;
const PAGE_SIZE = 20;
const CONFLICT_LIMIT = 20; // The API truncates conflicts at 20 and row problems at 50.

export function UploadsPage() {
  const { t, format } = useI18n();
  const [offset, setOffset] = useState(0);
  const history = useApi<ImportPage>(`/v1/imports?limit=${PAGE_SIZE}&offset=${offset}`);
  const [pending, setPending] = useState<ImportDetail | null>(null);
  const [failure, setFailure] = useState<ApiFailure | null>(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);

  /** One mutation at a time; afterwards the history always reflects the server. */
  async function run(action: () => Promise<string>) {
    if (busy) return;
    setBusy(true);
    setFailure(null);
    setNotice("");
    try {
      setNotice(await action());
    } catch (cause) {
      setFailure(asFailure(cause));
    } finally {
      setBusy(false);
      history.reload();
    }
  }

  function check(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = event.currentTarget.elements.namedItem("file");
    const file = input instanceof HTMLInputElement ? input.files?.[0] : undefined;
    if (!file) return;
    void run(async () => {
      setPending(null);
      if (file.size > MAX_BYTES) throw new ApiFailure("PAYLOAD_TOO_LARGE");
      const body = new FormData();
      body.append("file", file);
      setPending(await apiJson<ImportDetail>("/v1/imports/sales/validate", { method: "POST", body }));
      form.current?.reset();
      return "";
    });
  }

  function confirm(item: ImportDetail) {
    void run(async () => {
      await apiJson(`/v1/imports/${item.import_id}/commit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content_hash: item.content_hash }),
      });
      setPending(null);
      setOffset(0);
      return t("imported", { rows: format.integer(item.row_count) });
    });
  }

  function remove(item: ImportSummary) {
    void run(async () => {
      await apiFetch(`/v1/imports/${item.import_id}`, { method: "DELETE" });
      if (pending?.import_id === item.import_id) setPending(null);
      return t(item.status === "committed" ? "deleted" : "discarded");
    });
  }

  function review(item: ImportSummary) {
    void run(async () => {
      setPending(await apiJson<ImportDetail>(`/v1/imports/${item.import_id}`));
      return "";
    });
  }

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">{t("uploadTitle")}</h1>
      <Panel title={t("chooseFile")}>
        <p>{t("uploadHint")}</p>
        <a href="/sales-template.csv" download className="inline-block font-semibold text-primary underline">{t("downloadTemplate")}</a>
        <form ref={form} onSubmit={check} className="flex flex-wrap items-end gap-3">
          <label className="block min-w-0 text-sm">
            {t("chooseFile")}
            <input type="file" name="file" accept=".csv,text/csv" required className="mt-1 block w-full rounded border border-border p-2" />
          </label>
          <Button type="submit" disabled={busy}>{busy ? t("checking") : t("checkFile")}</Button>
        </form>
      </Panel>
      <p role="status" aria-live="polite" className={notice ? "rounded-xl border border-primary bg-white p-4 font-semibold" : "sr-only"}>{notice}</p>
      {failure ? <FailureNote failure={failure} /> : null}
      {failure && failure.details.length > 0 ? <Problems failure={failure} /> : null}
      {pending && pending.status === "validated" ? (
        <Preview item={pending} busy={busy} onConfirm={() => confirm(pending)} onDiscard={() => remove(pending)} />
      ) : null}
      <Panel title={t("historyTitle")}>
        {history.failure ? <FailureNote failure={history.failure} onRetry={history.reload} /> : null}
        {!history.data && history.loading ? <LoadingNote /> : null}
        {history.data ? <History page={history.data} busy={busy} onReview={review} onDelete={remove} /> : null}
        {history.data && (offset > 0 || history.data.has_more) ? (
          <div className="flex gap-3">
            <Button variant="outline" disabled={offset === 0 || history.loading} onClick={() => setOffset(offset - PAGE_SIZE)}>{t("newer")}</Button>
            <Button variant="outline" disabled={!history.data.has_more || history.loading} onClick={() => setOffset(offset + PAGE_SIZE)}>{t("older")}</Button>
          </div>
        ) : null}
      </Panel>
    </div>
  );
}

function ScrollTable({ label, headings, children }: { label: string; headings: string[]; children: React.ReactNode }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={label}>
      <table className="w-full text-left text-sm">
        <thead><tr>{headings.map((heading) => <th key={heading} scope="col" className="py-2 pr-4 whitespace-nowrap">{heading}</th>)}</tr></thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

function Problems({ failure }: { failure: ApiFailure }) {
  const { t, format } = useI18n();
  return (
    <Panel title={t("problemsTitle")}>
      {failure.details.length >= CONFLICT_LIMIT ? <p className="text-sm">{t("problemsFirst", { count: format.integer(failure.details.length) })}</p> : null}
      <ScrollTable label={t("problemsTitle")} headings={[t("row"), t("column"), t("problem")]}>
        {failure.details.map((detail) => (
          <tr key={`${detail.row}-${detail.field}-${detail.code}`} className="border-t border-border">
            <td className="py-2 pr-4 tabular-nums">{format.integer(detail.row)}</td>
            <td className="py-2 pr-4">{detail.field ? <code>{detail.field}</code> : "–"}</td>
            <td className="py-2 pr-4">{t(issueKey(detail.code))}</td>
          </tr>
        ))}
      </ScrollTable>
    </Panel>
  );
}

function Preview({ item, busy, onConfirm, onDiscard }: { item: ImportDetail; busy: boolean; onConfirm: () => void; onDiscard: () => void }) {
  const { t, format } = useI18n();
  const changed = item.transformations;
  const changes: [MessageKey, number][] = changed ? [
    ["changedNames", changed.product_names_normalized],
    ["changedSkus", changed.skus_normalized],
    ["changedDiscounts", changed.discounts_defaulted],
    ["changedTimes", changed.lines_without_time],
  ] : [];
  const applied = changes.filter(([, count]) => count > 0);
  return (
    <Panel title={t("previewTitle")}>
      <p className="font-semibold break-words">{item.filename}</p>
      <p>{t("previewSummary", {
        rows: format.integer(item.row_count), from: format.day(item.first_date),
        to: format.day(item.last_date), amount: format.money(item.net_revenue_bdt),
      })}</p>
      {changed ? (
        <div className="text-sm">
          <h3 className="font-semibold">{t("changesTitle")}</h3>
          {applied.length === 0 ? <p>{t("changedNothing")}</p> : (
            <ul className="list-disc pl-5">{applied.map(([key, count]) => <li key={key}>{t(key, { count: format.integer(count) })}</li>)}</ul>
          )}
        </div>
      ) : null}
      <div className="flex flex-wrap gap-3">
        <Button disabled={busy} onClick={onConfirm}>{t("confirmImport")}</Button>
        <Button variant="outline" disabled={busy} onClick={onDiscard}>{t("discard")}</Button>
      </div>
      <h3 className="text-sm font-semibold">{t("previewRows", { count: format.integer(item.preview.length) })}</h3>
      <ScrollTable
        label={t("previewTitle")}
        headings={[t("row"), t("orderId"), t("lineId"), t("date"), t("time"), t("product"), t("sku"), t("quantity"), t("unitPrice"), t("discount")]}
      >
        {item.preview.map((row) => (
          <tr key={row.row} className="border-t border-border align-top">
            <td className="py-2 pr-4 tabular-nums">{format.integer(row.row)}</td>
            <td className="py-2 pr-4">{row.order_id}</td>
            <td className="py-2 pr-4">{row.line_id}</td>
            <td className="py-2 pr-4 whitespace-nowrap">{format.day(row.order_date)}</td>
            <td className="py-2 pr-4">{row.order_time?.slice(0, 5) ?? "–"}</td>
            <td className="min-w-40 py-2 pr-4">
              {row.product_name}
              {row.source_product_name ? <span className="block text-xs whitespace-pre-wrap">{t("originally", { text: row.source_product_name })}</span> : null}
            </td>
            <td className="py-2 pr-4">{row.sku ?? "–"}</td>
            <td className="py-2 pr-4 tabular-nums">{format.integer(row.quantity)}</td>
            <td className="py-2 pr-4 tabular-nums">{format.money(row.unit_price)}</td>
            <td className="py-2 pr-4 tabular-nums">{format.money(row.discount_amount)}</td>
          </tr>
        ))}
      </ScrollTable>
    </Panel>
  );
}

const statusKeys: Record<ImportSummary["status"], MessageKey> = {
  validated: "statusValidated", committed: "statusCommitted", expired: "statusExpired",
};

function History({ page, busy, onReview, onDelete }: {
  page: ImportPage; busy: boolean; onReview: (item: ImportSummary) => void; onDelete: (item: ImportSummary) => void;
}) {
  const { t, format } = useI18n();
  const [asking, setAsking] = useState<string | null>(null);
  if (page.items.length === 0) return <p>{t("historyEmpty")}</p>;
  return (
    <ScrollTable label={t("historyTitle")} headings={[t("file"), t("rows"), t("period"), t("netRevenue"), t("status"), t("action")]}>
      {page.items.map((item) => (
        <tr key={item.import_id} className="border-t border-border align-top">
          <td className="min-w-40 py-2 pr-4 break-words">{item.filename}<span className="block text-xs">{format.moment(item.created_at)}</span></td>
          <td className="py-2 pr-4 tabular-nums">{format.integer(item.row_count)}</td>
          <td className="py-2 pr-4 whitespace-nowrap">{format.shortDay(item.first_date)} – {format.day(item.last_date)}</td>
          <td className="py-2 pr-4 tabular-nums">{format.money(item.net_revenue_bdt)}</td>
          <td className="py-2 pr-4">{t(statusKeys[item.status])}</td>
          <td className="min-w-48 py-2 pr-4">
            {asking === item.import_id ? (
              <div role="group" aria-label={t("delete")} className="space-y-2">
                <p>{t("deleteConfirm", { file: item.filename, rows: format.integer(item.row_count) })}</p>
                <div className="flex gap-2">
                  <Button disabled={busy} onClick={() => { setAsking(null); onDelete(item); }}>{t("deleteYes")}</Button>
                  <Button variant="outline" autoFocus onClick={() => setAsking(null)}>{t("cancel")}</Button>
                </div>
              </div>
            ) : (
              <div className="flex gap-2">
                {item.status === "validated" ? <Button variant="outline" disabled={busy} onClick={() => onReview(item)}>{t("review")}</Button> : null}
                <Button variant="outline" disabled={busy} onClick={() => setAsking(item.import_id)}>{t("delete")}</Button>
              </div>
            )}
          </td>
        </tr>
      ))}
    </ScrollTable>
  );
}
