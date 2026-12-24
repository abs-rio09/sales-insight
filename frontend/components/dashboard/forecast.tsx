"use client";

import { FailureNote, Panel } from "@/components/dashboard/feedback";
import { useApi, type SalesForecast } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function ForecastPanel() {
  const { t } = useI18n();
  const { data, failure, reload } = useApi<SalesForecast>("/v1/analytics/forecast?horizon=7");
  return (
    <Panel title={t("forecastTitle")}>
      {failure ? <FailureNote failure={failure} onRetry={reload} /> : data ? <Estimate forecast={data} /> : <p role="status">{t("loading")}</p>}
    </Panel>
  );
}

function Estimate({ forecast }: { forecast: SalesForecast }) {
  const { t, format } = useI18n();
  const [first] = forecast.predictions;
  const last = forecast.predictions.at(-1);
  if (forecast.status === "unavailable" || !first || !last || !forecast.data_through) {
    return <p>{forecast.reason === "NO_SALES" ? t("forecastNoSales") : t("forecastShort", { days: format.integer(forecast.history_days) })}</p>;
  }
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Dhaka" }).format(new Date());
  // The method predicts one constant daily value, so a single number is the honest display.
  return (
    <div className="space-y-3">
      <p className="text-2xl font-bold">{t("forecastPerDay", { amount: format.money(first.net_revenue_bdt) })}</p>
      <p className="text-sm">{t("showing", { from: format.day(first.bucket), to: format.day(last.bucket) })}</p>
      <p className="text-sm">{t("forecastBasis", { date: format.day(forecast.data_through) })}</p>
      {last.bucket < today ? <p role="note" className="text-sm font-semibold">{t("forecastOld")}</p> : null}
      {forecast.backtest ? <p className="text-sm">{t("forecastError", { amount: format.money(forecast.backtest.moving_average_mae_bdt) })}</p> : null}
    </div>
  );
}
