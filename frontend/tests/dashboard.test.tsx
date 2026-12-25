import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { OverviewPage } from "@/components/dashboard/overview";
import { SalesDetailPage } from "@/components/dashboard/sales-detail";
import { DashboardShell } from "@/components/dashboard/shell";
import { UploadsPage } from "@/components/dashboard/uploads";
import { setLocale } from "@/lib/i18n";
import { setSalesRange } from "@/lib/sales-range";
import { forgetSession, signIn } from "@/lib/session";

const auth = vi.hoisted(() => ({ signInWithPassword: vi.fn(), signOut: vi.fn(), getSession: vi.fn() }));
vi.mock("@supabase/supabase-js", () => ({ createClient: () => ({ auth }) }));
vi.mock("next/navigation", () => ({ usePathname: () => "/dashboard" }));

type Reply = { status?: number; body?: unknown };
let replies: Record<string, Reply | ((init: RequestInit) => Reply | Promise<Reply>)>;
const fetchMock = vi.fn(async (url: string, init: RequestInit) => {
  const path = url.replace("http://127.0.0.1:8000", "");
  const key = `${init.method ?? "GET"} ${path}`;
  const match = replies[key] ?? replies[key.split("?")[0]];
  if (!match) throw new Error(`Unexpected request ${key}`);
  const { status = 200, body } = typeof match === "function" ? await match(init) : match;
  return new Response(body === undefined ? null : JSON.stringify(body), { status });
});

const kpis = { gross_sales_bdt: "1050.00", discount_bdt: "50.00", net_revenue_bdt: "1000.00", orders: 4, units_sold: 6, average_order_value_bdt: "250.00" };
const distribution = (size: number, peaks: number[], covered = 5) => ({
  buckets: Array.from({ length: size }, (_, value) => ({ value, net_revenue_bdt: peaks.includes(value) ? "500.00" : "0.00" })),
  peaks, lines_covered: covered, lines_total: 6,
});
const overview = {
  range: { name: "30d", start_date: "2026-11-01", end_date: "2026-11-30", granularity: "day" },
  currency: "BDT", timezone: "Asia/Dhaka", kpis,
  previous: { start_date: "2026-10-02", end_date: "2026-10-31", kpis, net_revenue_change_percent: "-12.50" },
  series: [{ bucket: "2026-11-01", net_revenue_bdt: "1000.00" }, { bucket: "2026-11-02", net_revenue_bdt: "0.00" }],
  products: [{ name: "<b>Saree</b>", sku_based: false, net_revenue_bdt: "1000.00", units_sold: 6, orders: 4, share_percent: "100.00", abc_class: "A" }],
  product_count: 1, abc: [{ abc_class: "A", products: 1, net_revenue_bdt: "1000.00" }],
  weekdays: distribution(7, [0, 4]), hours: distribution(24, [14]),
};
const empty = { ...overview, kpis: { ...kpis, orders: 0 }, products: [], series: [] };
const noForecast = { status: "unavailable", reason: "INSUFFICIENT_HISTORY", method: "trailing_7_day_mean", data_through: "2026-11-30", history_days: 5, predictions: [], backtest: null };
const summary = {
  import_id: "11111111-1111-1111-1111-111111111111", filename: "november.csv", status: "validated", row_count: 2,
  first_date: "2026-11-01", last_date: "2026-11-02", net_revenue_bdt: "1000.00", content_hash: "a".repeat(64),
  created_at: "2026-12-01T00:00:00Z", committed_at: null, expires_at: "2026-12-02T00:00:00Z",
};
const detail = {
  ...summary,
  preview: [{ row: 2, order_id: "007", line_id: "L1", order_date: "2026-11-01", order_time: null, product_name: "Red cap", source_product_name: " Red  cap", sku: null, quantity: 1, unit_price: "10.00", discount_amount: "0.00" }],
  transformations: { product_names_normalized: 1, skus_normalized: 0, discounts_defaulted: 0, lines_without_time: 0 },
};

beforeEach(async () => {
  vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "http://127.0.0.1:54321");
  vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "sb_publishable_synthetic_fixture");
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockClear();
  auth.signInWithPassword.mockResolvedValue({ data: { session: {} }, error: null });
  auth.getSession.mockResolvedValue({ data: { session: { access_token: "synthetic-token" } }, error: null });
  auth.signOut.mockResolvedValue({ error: null });
  setLocale("en");
  setSalesRange({ name: "30d" });
  await signIn("synthetic@example.test", "password");
  replies = {
    "GET /v1/workspace": { body: { workspace_id: "x" } },
    "GET /v1/analytics/sales": { body: overview },
    "GET /v1/analytics/forecast": { body: noForecast },
    "GET /v1/imports": { body: { items: [], has_more: false } },
  };
});

describe("dashboard access", () => {
  it("asks for sign-in and sends no request without a session", () => {
    forgetSession();
    render(<DashboardShell><p>private</p></DashboardShell>);
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login");
    expect(screen.queryByText("private")).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("creates a workspace on first use, then shows the content", async () => {
    replies["GET /v1/workspace"] = { status: 404, body: { error: { code: "NOT_FOUND", details: [] } } };
    replies["POST /v1/workspace/onboard"] = (init) => {
      expect(init.body).toBe(JSON.stringify({ name: "My shop" }));
      replies["GET /v1/workspace"] = { body: { workspace_id: "x" } };
      return { body: { workspace_id: "x" } };
    };
    render(<DashboardShell><p>private</p></DashboardShell>);
    fireEvent.change(await screen.findByLabelText("Shop name"), { target: { value: " My shop " } });
    fireEvent.click(screen.getByRole("button", { name: "Create workspace" }));
    expect(await screen.findByText("private")).toBeInTheDocument();
  });

  it("returns to sign-in when the API rejects the session", async () => {
    replies["GET /v1/workspace"] = { status: 401, body: { error: { code: "UNAUTHENTICATED", details: [] } } };
    render(<DashboardShell><p>private</p></DashboardShell>);
    expect(await screen.findByRole("link", { name: "Sign in" })).toBeInTheDocument();
  });

  it("switches language and the document language together", async () => {
    render(<DashboardShell><p>private</p></DashboardShell>);
    await screen.findByText("private");
    fireEvent.click(screen.getByRole("button", { name: "বাংলা" }));
    expect(screen.getByRole("link", { name: "সারসংক্ষেপ" })).toHaveAttribute("aria-current", "page");
    expect(document.documentElement.lang).toBe("bn");
  });
});

describe("sales pages", () => {
  it("shows exact amounts, the change and escaped product names", async () => {
    render(<OverviewPage />);
    expect(await screen.findByText("After ৳50.00 in discounts")).toBeInTheDocument();
    expect(screen.getByText("12.50% less than the previous period")).toBeInTheDocument();
    expect(screen.getByText("<b>Saree</b>")).toBeInTheDocument();
    expect(await screen.findByText(/You have 5/)).toBeInTheDocument();
    const table = within(screen.getByRole("region", { name: "Date" }));
    expect(table.getByRole("rowheader", { name: "2 Nov 2026" })).toBeInTheDocument();
    const [, init] = fetchMock.mock.calls[0];
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer synthetic-token");
    expect(init.credentials).toBe("omit");
  });

  it("formats Bangla digits and dates", async () => {
    act(() => setLocale("bn"));
    render(<OverviewPage />);
    expect(await screen.findByText(/৫০\.০০৳ ছাড় বাদ/)).toBeInTheDocument();
  });

  it("explains an empty period and links to uploads", async () => {
    replies["GET /v1/analytics/sales"] = { body: empty };
    render(<OverviewPage />);
    expect(await screen.findByRole("link", { name: "Upload sales" })).toHaveAttribute("href", "/dashboard/uploads");
  });

  it("shows a safe error and retries", async () => {
    replies["GET /v1/analytics/sales"] = { status: 500, body: { error: { code: "INTERNAL_ERROR", message: "private-detail", details: [] } } };
    render(<OverviewPage />);
    expect(await screen.findByRole("alert")).not.toHaveTextContent("private-detail");
    replies["GET /v1/analytics/sales"] = { body: overview };
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("After ৳50.00 in discounts")).toBeInTheDocument();
  });

  it("never lets a slow older range replace a newer one", async () => {
    let release: (reply: Reply) => void = () => undefined;
    replies["GET /v1/analytics/sales?range=30d"] = () => new Promise<Reply>((resolve) => { release = resolve; });
    replies["GET /v1/analytics/sales?range=7d"] = { body: empty };
    render(<OverviewPage />);
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Last 7 days" }));
    await screen.findByText("No sales in this period");
    await act(async () => release({ body: overview }));
    expect(screen.queryByText("After ৳50.00 in discounts")).not.toBeInTheDocument();
  });

  it("validates custom dates before requesting them", async () => {
    render(<OverviewPage />);
    await screen.findByText("After ৳50.00 in discounts");
    fireEvent.click(screen.getByRole("button", { name: "Custom dates" }));
    const choose = (start: string, end: string) => {
      fireEvent.change(screen.getByLabelText("From"), { target: { value: start } });
      fireEvent.change(screen.getByLabelText("To"), { target: { value: end } });
      fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    };
    const before = fetchMock.mock.calls.length;
    choose("2026-11-10", "2026-11-01");
    expect(screen.getByRole("alert")).toHaveTextContent("at most 366 days");
    expect(fetchMock.mock.calls).toHaveLength(before);
    choose("2026-11-01", "2026-11-10");
    await waitFor(() => expect(fetchMock.mock.lastCall?.[0]).toContain("start_date=2026-11-01&end_date=2026-11-10"));
  });

  it("discloses tied peaks and missing order times", async () => {
    render(<SalesDetailPage />);
    expect(await screen.findByText("Busiest: Mon, Fri")).toBeInTheDocument();
    expect(screen.getByText("Based on 5 of 6 sales lines that have a time.")).toBeInTheDocument();
  });
});

describe("exports", () => {
  it("downloads the period on screen and reports failures", async () => {
    const saved: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) { saved.push(this.download); });
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:synthetic", revokeObjectURL: () => undefined }));
    replies["GET /v1/exports/report?format=csv&range=30d"] = { body: "synthetic" };
    replies["GET /v1/exports/sales"] = { status: 503, body: { error: { code: "SERVICE_UNAVAILABLE", details: [] } } };
    render(<OverviewPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Report (CSV)" }));
    await waitFor(() => expect(saved).toEqual(["report-2026-11-01-to-2026-11-30.csv"]));
    await waitFor(() => expect(screen.getByRole("button", { name: "Sales rows (JSON)" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Sales rows (JSON)" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("could not be reached");
    expect(saved).toHaveLength(1);
  });
});

describe("uploads", () => {
  function choose(file = new File(["a"], "november.csv", { type: "text/csv" })) {
    const input = screen.getByLabelText("CSV file");
    fireEvent.change(input, { target: { files: [file] } });
    fireEvent.submit(input.closest("form") as HTMLFormElement);
  }

  it("previews, confirms with the shown hash and refreshes the history", async () => {
    replies["POST /v1/imports/sales/validate"] = { status: 201, body: detail };
    replies[`POST /v1/imports/${summary.import_id}/commit`] = (init) => {
      expect(init.body).toBe(JSON.stringify({ content_hash: summary.content_hash }));
      replies["GET /v1/imports"] = { body: { items: [{ ...summary, status: "committed" }], has_more: false } };
      return { body: { ...detail, status: "committed", preview: [] } };
    };
    render(<UploadsPage />);
    await screen.findByText("No imports yet.");
    choose();
    expect(await screen.findByText("007")).toBeInTheDocument();
    expect(screen.getByText(/1 product names/)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: "Confirm import" }));
    expect(await screen.findByText("2 rows were imported.")).toBeInTheDocument();
    expect(await screen.findByText("Imported")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirm import" })).not.toBeInTheDocument();
  });

  it("lists each problem with its row, column and fix", async () => {
    replies["POST /v1/imports/sales/validate"] = { status: 422, body: { error: { code: "CSV_INVALID", details: [{ row: 3, field: "order_date", code: "INVALID_DATE" }] } } };
    render(<UploadsPage />);
    choose();
    const problems = within(await screen.findByRole("region", { name: "Fix these rows and upload again" }));
    expect(problems.getByText("order_date")).toBeInTheDocument();
    expect(problems.getByText("Use a real date written like 2026-11-30")).toBeInTheDocument();
  });

  it("refuses an oversized file without uploading it", async () => {
    const file = new File(["a"], "big.csv");
    Object.defineProperty(file, "size", { value: 5 * 1024 * 1024 + 1 });
    render(<UploadsPage />);
    choose(file);
    expect(await screen.findByRole("alert")).toHaveTextContent("too large");
    expect(fetchMock.mock.calls.some(([, init]) => init.method === "POST")).toBe(false);
  });

  it("deletes only after a second confirmation", async () => {
    replies["GET /v1/imports"] = { body: { items: [{ ...summary, status: "committed" }], has_more: false } };
    replies[`DELETE /v1/imports/${summary.import_id}`] = { status: 204 };
    const deletions = () => fetchMock.mock.calls.filter(([, init]) => init.method === "DELETE").length;
    render(<UploadsPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Delete" }));
    expect(screen.getByText(/cannot be undone/)).toBeInTheDocument();
    expect(deletions()).toBe(0);
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete" }));
    expect(await screen.findByText("The import and its sales were deleted.")).toBeInTheDocument();
    expect(deletions()).toBe(1);
  });
});
