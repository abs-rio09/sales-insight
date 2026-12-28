"use client";

import { MoneyChart } from "@/components/dashboard/charts";
import { Panel } from "@/components/dashboard/feedback";
import { SalesPage } from "@/components/dashboard/overview";
import { ProductTable } from "@/components/dashboard/products";
import type { Distribution, SalesOverview } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function SalesDetailPage() {
  const { t, format } = useI18n();
  return (
    <SalesPage title={t("salesDetail")}>
      {(sales) => (
        <>
          <AbcSummary sales={sales} />
          <Panel title={t("allProducts")}>
            <p className="text-sm">{t("showingProducts", { shown: format.integer(sales.products.length), total: format.integer(sales.product_count) })}</p>
            <ProductTable products={sales.products} />
          </Panel>
          <div className="grid gap-6 lg:grid-cols-2">
            <Panel title={t("weekdayTitle")}>
              <Peaks distribution={sales.weekdays} label={format.weekday} />
              <MoneyChart kind="bar" labelHeading={t("weekday")} points={points(sales.weekdays, format.weekday)} />
            </Panel>
            <Panel title={t("hourTitle")}>
              {sales.hours.lines_covered === 0 ? <p>{t("noTimes")}</p> : (
                <>
                  <Peaks distribution={sales.hours} label={format.hour} />
                  <p className="text-sm">{t("hourCoverage", { covered: format.integer(sales.hours.lines_covered), total: format.integer(sales.hours.lines_total) })}</p>
                  <MoneyChart kind="bar" labelHeading={t("hour")} points={points(sales.hours, format.hour)} />
                </>
              )}
            </Panel>
          </div>
        </>
      )}
    </SalesPage>
  );
}

function points(distribution: Distribution, label: (value: number) => string) {
  return distribution.buckets.map((bucket) => ({
    key: String(bucket.value),
    axisLabel: label(bucket.value),
    fullLabel: label(bucket.value),
    amount: bucket.net_revenue_bdt,
  }));
}

function Peaks({ distribution, label }: { distribution: Distribution; label: (value: number) => string }) {
  const { t } = useI18n();
  if (distribution.peaks.length === 0) return null;
  return <p className="font-semibold">{t("busiest", { names: distribution.peaks.map(label).join(", ") })}</p>;
}

function AbcSummary({ sales }: { sales: SalesOverview }) {
  const { t, format } = useI18n();
  if (sales.abc.length === 0) return null;
  return (
    <Panel title={t("abcTitle")}>
      <p className="text-sm">{t("abcHint")}</p>
      <dl className="grid gap-4 sm:grid-cols-3">
        {sales.abc.map((group) => (
          <div key={group.abc_class} className="rounded-lg bg-muted p-4">
            <dt className="font-semibold">{t("abcGroup", { name: group.abc_class })}</dt>
            <dd className="mt-1 text-xl font-bold">{format.money(group.net_revenue_bdt)}</dd>
            <dd className="text-sm">{t("abcProducts", { count: format.integer(group.products) })}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}
