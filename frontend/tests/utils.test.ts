import { describe, expect, it } from "vitest";
import { cn } from "@/lib/utils";

describe("cn", () => {
  it("joins truthy class names and drops falsy ones", () => {
    expect(cn("px-2", false, undefined, null, "font-bold")).toBe("px-2 font-bold");
  });

  it("lets the later Tailwind utility win a conflict", () => {
    expect(cn("px-2 text-sm", "px-4")).toBe("text-sm px-4");
  });

  it("supports conditional object syntax", () => {
    expect(cn({ hidden: false, block: true }, "mt-1")).toBe("block mt-1");
  });
});
