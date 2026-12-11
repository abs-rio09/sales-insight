import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PendingFeature } from "@/components/pending-feature";

describe("PendingFeature", () => {
  it("shows the feature title and its batch as not enabled", () => {
    render(<PendingFeature title="Sales dashboard" batch="Batch 05" />);
    expect(screen.getByRole("heading", { level: 1, name: "Sales dashboard" })).toBeInTheDocument();
    expect(screen.getByText("Not enabled · Batch 05")).toBeInTheDocument();
  });

  it("warns users not to enter customer data or credentials", () => {
    render(<PendingFeature title="Uploads" batch="Batch 04" />);
    expect(screen.getByText(/Do not enter customer information or credentials/)).toBeInTheDocument();
  });

  it("links back to the home page", () => {
    render(<PendingFeature title="Uploads" batch="Batch 04" />);
    expect(screen.getByRole("link", { name: "Return home" })).toHaveAttribute("href", "/");
  });
});
