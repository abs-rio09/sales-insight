"use client";

import { useCallback, useEffect, useState } from "react";
import { accessToken, forgetSession } from "@/lib/session";

const allowedBases = new Set(["http://127.0.0.1:8000", "http://localhost:8000"]);
const TIMEOUT_MS = 60_000;

// These mirror the Pydantic response models in backend/app/sales_analytics.py and import_api.py.
export type Kpis = {
  gross_sales_bdt: string;
  discount_bdt: string;
  net_revenue_bdt: string;
  orders: number;
  units_sold: number;
  average_order_value_bdt: string;
};
export type SeriesPoint = { bucket: string; net_revenue_bdt: string };
export type AbcClass = "A" | "B" | "C";
export type Product = {
  name: string;
  sku_based: boolean;
  net_revenue_bdt: string;
  units_sold: number;
  orders: number;
  share_percent: string | null;
  abc_class: AbcClass | null;
};
export type Distribution = {
  buckets: { value: number; net_revenue_bdt: string }[];
  peaks: number[];
  lines_covered: number;
  lines_total: number;
};
export type RangeName = "7d" | "30d" | "90d" | "all" | "custom";
export type SalesOverview = {
  range: { name: RangeName; start_date: string | null; end_date: string | null; granularity: "day" | "month" };
  currency: "BDT";
  timezone: "Asia/Dhaka";
  kpis: Kpis;
  previous: { start_date: string; end_date: string; kpis: Kpis; net_revenue_change_percent: string | null } | null;
  series: SeriesPoint[];
  products: Product[];
  product_count: number;
  abc: { abc_class: AbcClass; products: number; net_revenue_bdt: string }[];
  weekdays: Distribution;
  hours: Distribution;
};
export type SalesForecast = {
  status: "available" | "unavailable";
  reason: "NO_SALES" | "INSUFFICIENT_HISTORY" | null;
  method: "trailing_7_day_mean";
  data_through: string | null;
  history_days: number;
  predictions: SeriesPoint[];
  backtest: {
    holdout_start: string;
    holdout_days: number;
    moving_average_mae_bdt: string;
    naive_mae_bdt: string;
  } | null;
};
export type ImportSummary = {
  import_id: string;
  filename: string;
  status: "validated" | "committed" | "expired";
  row_count: number;
  first_date: string;
  last_date: string;
  net_revenue_bdt: string;
  content_hash: string;
  created_at: string;
  committed_at: string | null;
  expires_at: string;
};
export type PreviewRow = {
  row: number;
  order_id: string;
  line_id: string;
  order_date: string;
  order_time: string | null;
  product_name: string;
  source_product_name: string | null;
  sku: string | null;
  quantity: number;
  unit_price: string;
  discount_amount: string;
};
export type Transformations = {
  product_names_normalized: number;
  skus_normalized: number;
  discounts_defaulted: number;
  lines_without_time: number;
};
export type ImportDetail = ImportSummary & { preview: PreviewRow[]; transformations?: Transformations };
export type ImportPage = { items: ImportSummary[]; has_more: boolean };
export type ErrorDetail = { row: number; field: string | null; code: string };

/** Carries only the API's bounded error code and row/field/code details. */
export class ApiFailure extends Error {
  constructor(
    readonly code: string,
    readonly status = 0,
    readonly details: ErrorDetail[] = [],
  ) {
    super(code);
  }
}

function isDetail(value: unknown): value is ErrorDetail {
  return typeof value === "object" && value !== null && "row" in value && typeof value.row === "number"
    && "field" in value && (value.field === null || typeof value.field === "string")
    && "code" in value && typeof value.code === "string";
}

function toFailure(status: number, body: unknown): ApiFailure {
  if (typeof body === "object" && body !== null && "error" in body) {
    const error = body.error;
    if (typeof error === "object" && error !== null && "code" in error && typeof error.code === "string") {
      const details = "details" in error && Array.isArray(error.details) ? error.details.filter(isDetail) : [];
      return new ApiFailure(error.code, status, details);
    }
  }
  return new ApiFailure("UNEXPECTED_RESPONSE", status);
}

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
  if (!allowedBases.has(base)) throw new ApiFailure("BACKEND_NOT_ALLOWED");
  const token = await accessToken();
  if (!token) {
    forgetSession();
    throw new ApiFailure("UNAUTHENTICATED", 401);
  }
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(base + path, {
      ...init,
      headers: { ...init.headers, Authorization: `Bearer ${token}` },
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      signal: init.signal ? AbortSignal.any([init.signal, timeout]) : timeout,
    });
  } catch (cause) {
    if (init.signal?.aborted) throw cause;
    throw new ApiFailure("NETWORK");
  }
  if (response.ok) return response;
  if (response.status === 401) forgetSession();
  throw toFailure(response.status, await response.json().catch(() => null));
}

export async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(path, init);
  return (await response.json()) as T;
}

export function asFailure(cause: unknown): ApiFailure {
  return cause instanceof ApiFailure ? cause : new ApiFailure("NETWORK");
}

type Loaded<T> = { key: string; data?: T; failure?: ApiFailure };

/** Loads a path. A newer path aborts the older request, so stale results never win. */
export function useApi<T>(path: string) {
  const [attempt, setAttempt] = useState(0);
  const [loaded, setLoaded] = useState<Loaded<T>>({ key: "" });
  const key = `${attempt} ${path}`;
  useEffect(() => {
    const controller = new AbortController();
    apiJson<T>(path, { signal: controller.signal }).then(
      (data) => {
        if (!controller.signal.aborted) setLoaded({ key, data });
      },
      (cause: unknown) => {
        if (!controller.signal.aborted) setLoaded({ key, failure: asFailure(cause) });
      },
    );
    return () => controller.abort();
  }, [key, path]);
  const reload = useCallback(() => setAttempt((value) => value + 1), []);
  return { data: loaded.data, failure: loaded.failure, loading: loaded.key !== key, reload };
}
