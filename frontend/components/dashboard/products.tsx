"use client";

import type { Product } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function ProductTable({ products }: { products: Product[] }) {
  const { t, format } = useI18n();
  const largest = Math.max(...products.map((item) => Number(item.net_revenue_bdt)), 1);
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={t("product")}>
      <table className="w-full min-w-[34rem] text-left text-sm">
        <thead>
          <tr>
            <th scope="col" className="py-2 pr-3">{t("product")}</th>
            <th scope="col" className="py-2 pr-3 text-right">{t("netRevenue")}</th>
            <th scope="col" className="py-2 pr-3 text-right">{t("share")}</th>
            <th scope="col" className="py-2 pr-3 text-right">{t("unitsSold")}</th>
            <th scope="col" className="py-2 text-center">{t("group")}</th>
          </tr>
        </thead>
        <tbody>
          {products.map((item, index) => (
            // Names can repeat across SKUs, so the stable rank completes the key.
            <tr key={`${index}-${item.name}`} className="border-t border-border align-top">
              <th scope="row" className="py-2 pr-3 font-medium">
                <span className="break-words">{item.name}</span>
                <span aria-hidden="true" className="mt-1 block h-1.5 rounded-r bg-primary" style={{ width: `${(Number(item.net_revenue_bdt) / largest) * 100}%` }} />
              </th>
              <td className="py-2 pr-3 text-right tabular-nums">{format.money(item.net_revenue_bdt)}</td>
              <td className="py-2 pr-3 text-right tabular-nums">{item.share_percent === null ? "–" : `${format.decimal(item.share_percent)}%`}</td>
              <td className="py-2 pr-3 text-right tabular-nums">{format.integer(item.units_sold)}</td>
              <td className="py-2 text-center font-semibold">{item.abc_class ?? "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
