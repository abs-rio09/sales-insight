"use client";

import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useI18n } from "@/lib/i18n";

const SERIES = "#166b54";
const GRID = "#d8e2db";
const INK = "#4a5f5b";

export type ChartPoint = { key: string; axisLabel: string; fullLabel: string; amount: string };

/** Numbers are for drawing only; labels and the table always show the exact decimal string. */
export function MoneyChart({ kind, points, labelHeading }: { kind: "line" | "bar"; points: ChartPoint[]; labelHeading: string }) {
  const { t, format } = useI18n();
  const data = points.map((point) => ({ ...point, value: Number(point.amount) }));
  const shared = (
    <>
      <CartesianGrid stroke={GRID} vertical={false} />
      <XAxis dataKey="axisLabel" tick={{ fill: INK, fontSize: 12 }} tickLine={false} axisLine={{ stroke: GRID }} minTickGap={16} />
      <YAxis tickFormatter={format.compact} tick={{ fill: INK, fontSize: 12 }} tickLine={false} axisLine={false} width={52} />
      <Tooltip cursor={kind === "bar" ? { fill: "#e7efe9" } : { stroke: INK }} content={({ active, payload }) => <PointTooltip active={active} point={payload?.[0]?.payload as ChartPoint | undefined} />} />
    </>
  );
  const margin = { top: 8, right: 8, bottom: 0, left: 0 };
  return (
    <div>
      <div aria-hidden="true" className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 320, height: 256 }}>
          {kind === "line" ? (
            <LineChart data={data} margin={margin} accessibilityLayer={false}>
              {shared}
              <Line dataKey="value" type="linear" stroke={SERIES} strokeWidth={2} dot={data.length <= 14 ? { r: 3, fill: SERIES } : false} activeDot={{ r: 5 }} isAnimationActive={false} />
            </LineChart>
          ) : (
            <BarChart data={data} margin={margin} accessibilityLayer={false}>
              {shared}
              <Bar dataKey="value" fill={SERIES} radius={[4, 4, 0, 0]} maxBarSize={36} isAnimationActive={false} />
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer font-semibold text-primary">{t("viewTable")}</summary>
        <div className="mt-2 max-h-72 overflow-auto" tabIndex={0} role="region" aria-label={labelHeading}>
          <table className="w-full text-left">
            <thead><tr><th scope="col" className="py-1 pr-4">{labelHeading}</th><th scope="col" className="py-1 text-right">{t("netRevenue")}</th></tr></thead>
            <tbody>
              {points.map((point) => (
                <tr key={point.key} className="border-t border-border">
                  <th scope="row" className="py-1 pr-4 font-normal">{point.fullLabel}</th>
                  <td className="py-1 text-right tabular-nums">{format.money(point.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}

function PointTooltip({ active, point }: { active: boolean; point: ChartPoint | undefined }) {
  const { format } = useI18n();
  if (!active || !point) return null;
  return (
    <div className="rounded-lg border border-border bg-white px-3 py-2 text-sm shadow-sm">
      <p className="font-semibold tabular-nums">{format.money(point.amount)}</p>
      <p>{point.fullLabel}</p>
    </div>
  );
}
