import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Privacy from "@/app/privacy/page";
import Terms from "@/app/terms/page";
import { ImportGuidance } from "@/components/import-guidance";

describe("public development preview guidance", () => {
  it("distinguishes planned privacy controls from enabled functionality", () => {
    render(<Privacy />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("development preview");
    expect(screen.getByRole("note")).toHaveTextContent("not a production privacy policy");
    expect(screen.getByText(/not yet an enabled import service/)).toBeInTheDocument();
    expect(screen.getByText(/No live AI provider is connected/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Terms preview" })).toHaveAttribute("href", "/terms");
  });

  it("describes terms as a draft and does not promise business results", () => {
    render(<Terms />);
    expect(screen.getByRole("note")).toHaveTextContent("not approved");
    expect(screen.getByText(/do not represent your business or guarantee future sales/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Privacy notice preview" })).toHaveAttribute("href", "/privacy");
  });

  it("provides the canonical required and optional CSV columns", () => {
    render(<ImportGuidance />);
    expect(screen.getByText("order_id, line_id, order_date, product_name, quantity, unit_price")).toBeInTheDocument();
    expect(screen.getByText("order_time, sku, discount_amount")).toBeInTheDocument();
    expect(screen.getByText(/each line ID must be unique/)).toBeInTheDocument();
    expect(screen.getByText("BDT · Asia/Dhaka")).toBeInTheDocument();
  });

  it("explains where to import synthetic data and provides accessible bilingual guidance", () => {
    const { container } = render(<ImportGuidance />);
    expect(screen.getByText(/sign in and open the dashboard/)).toBeInTheDocument();
    expect(container.querySelector('[lang="bn"]')).not.toBeNull();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Preview information" })).toBeInTheDocument();
  });
});
