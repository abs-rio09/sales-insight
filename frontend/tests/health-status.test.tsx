import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { HealthStatus } from "@/components/health-status";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function clickCheck() {
  fireEvent.click(screen.getByRole("button", { name: "Check backend" }));
}

describe("HealthStatus", () => {
  it("starts unchecked and does not call the network on render", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<HealthStatus />);
    expect(screen.getByRole("status")).toHaveTextContent("Not checked");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("reports a reachable backend for a valid /health response", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000");
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ status: "ok" }));
    vi.stubGlobal("fetch", fetchMock);
    render(<HealthStatus />);
    clickCheck();
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Backend reachable. Business features are not ready."),
    );
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:8000/health");
    expect(init).toMatchObject({ cache: "no-store", credentials: "omit", redirect: "error" });
  });

  it("rejects a response whose status field is not ok", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ status: "degraded" })));
    render(<HealthStatus />);
    clickCheck();
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Unexpected backend response."));
  });

  it("rejects a non-2xx response even with an ok body", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ status: "ok" }, 503)));
    render(<HealthStatus />);
    clickCheck();
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Unexpected backend response."));
  });

  it("reports the backend as unavailable when fetch fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    render(<HealthStatus />);
    clickCheck();
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Backend unavailable. Start the local FastAPI service."),
    );
    expect(screen.getByRole("button", { name: "Check backend" })).toBeEnabled();
  });

  it("refuses any API base URL outside the documented local backend", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://evil.example.com");
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<HealthStatus />);
    clickCheck();
    expect(screen.getByRole("status")).toHaveTextContent("Only the documented local backend is supported.");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("disables the button while a check is in flight", async () => {
    let resolve!: (value: Response) => void;
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise<Response>((r) => { resolve = r; })));
    render(<HealthStatus />);
    clickCheck();
    const button = screen.getByRole("button", { name: "Check backend" });
    await waitFor(() => expect(button).toBeDisabled());
    expect(screen.getByRole("status")).toHaveTextContent("Checking local service…");
    resolve(jsonResponse({ status: "ok" }));
    await waitFor(() => expect(button).toBeEnabled());
  });
});
