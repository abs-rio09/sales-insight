"use client";

import Link from "next/link";
import { MoneyChart } from "@/components/dashboard/charts";
import { ExportButtons } from "@/components/dashboard/export-buttons";
import { FailureNote, LoadingNote, Panel } from "@/components/dashboard/feedback";
import { ForecastPanel } from "@/components/dashboard/forecast";
import { ProductTable } from "@/components/dashboard/products";
import { RangeFilter } from "@/components/dashboard/range-filter";
import { useApi, type SalesOverview } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { rangeQuery, useSalesRange } from "@/lib/sales-range";

/** Filter, loading, error and empty states shared by the sales pages. */
export function SalesPage({ title, children }: { title: string; children: (sales: SalesOverview) => React.ReactNode }) {
  const { t } = useI18n();
  const range = useSalesRange();
  const { data, failure, loading, reload } = useApi<SalesOverview>(`/v1/analytics/sales?${rangeQuery(range)}`);
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">{title}</h1>
      <RangeFilter shown={loading ? undefined : data?.range} />
      {failure && !loading ? <FailureNote failure={failure} onRetry={reload} /> : null}
      {loading && !data ? <LoadingNote /> : null}
      {data ? (
        <div aria-busy={loading} className={loading ? "space-y-6 opacity-60" : "space-y-6"}>
          {data.kpis.orders === 0 ? (
            <Panel title={t("noSalesTitle")}>
              <p>{t("noSalesHint")}</p>
              <Link href="/dashboard/uploads" className="font-semibold text-primary underline">{t("goUpload")}</Link>
            </Panel>
          ) : (
            <>
              <ExportButtons shown={data.range} />
              {children(data)}
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}

export function OverviewPage() {
  const { t, format } = useI18n();
  return (
    <SalesPage title={t("overview")}>
      {(sales) => {
        const monthly = sales.range.granularity === "month";
        return (
          <>
            <KpiCards sales={sales} />
            <Panel title={t(monthly ? "revenueMonthly" : "revenueDaily")}>
              <MoneyChart
                kind="line"
                labelHeading={t(monthly ? "month" : "date")}
                points={sales.series.map((point) => ({
                  key: point.bucket,
                  axisLabel: monthly ? format.month(point.bucket) : format.shortDay(point.bucket),
                  fullLabel: monthly ? format.month(point.bucket) : format.day(point.bucket),
                  amount: point.net_revenue_bdt,
                }))}
              />
            </Panel>
            <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
              <Panel title={t("topProducts")}>
                <ProductTable products={sales.products.slice(0, 10)} />
                <Link href="/dashboard/sales" className="inline-block font-semibold text-primary underline">{t("seeAllProducts")}</Link>
              </Panel>
              <ForecastPanel />
            </div>
          </>
        );
      }}
    </SalesPage>
  );
}

function KpiCards({ sales }: { sales: SalesOverview }) {
  const { t, format } = useI18n();
  const { kpis } = sales;
  const cards = [
    { label: t("netRevenue"), value: format.money(kpis.net_revenue_bdt), note: t("afterDiscount", { amount: format.money(kpis.discount_bdt) }) },
    { label: t("orders"), value: format.integer(kpis.orders) },
    { label: t("unitsSold"), value: format.integer(kpis.units_sold) },
    { label: t("averageOrder"), value: format.money(kpis.average_order_value_bdt) },
  ];
  return (
    <div className="space-y-3">
      <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => (
          <div key={card.label} className="min-w-0 rounded-xl border border-border bg-white p-5">
            <dt className="text-sm">{card.label}</dt>
            <dd className="mt-1 text-2xl font-bold break-words">{card.value}</dd>
            {card.note ? <dd className="mt-1 text-sm">{card.note}</dd> : null}
          </div>
        ))}
      </dl>
      {sales.previous ? <p className="font-semibold"><Change percent={sales.previous.net_revenue_change_percent} /></p> : null}
      <p className="text-sm">{t("notProfit")}</p>
    </div>
  );
}

function Change({ percent }: { percent: string | null }) {
  const { t, format } = useI18n();
  if (percent === null) return t("changeUnavailable");
  if (Number(percent) === 0) return t("changeSame");
  const down = percent.startsWith("-");
  return t(down ? "changeDown" : "changeUp", { percent: format.decimal(percent.replace("-", "")) });
}
