"use client";

import { useSyncExternalStore } from "react";
import type { RangeName } from "@/lib/api";

export type SalesRange = { name: Exclude<RangeName, "custom"> } | { name: "custom"; start: string; end: string };

// Shared so that the choice survives moving between dashboard pages.
const initial: SalesRange = { name: "30d" };
const listeners = new Set<() => void>();
let current: SalesRange = initial;

export function setSalesRange(range: SalesRange): void {
  current = range;
  listeners.forEach((notify) => notify());
}

function subscribe(notify: () => void) {
  listeners.add(notify);
  return () => {
    listeners.delete(notify);
  };
}

export function useSalesRange(): SalesRange {
  return useSyncExternalStore(subscribe, () => current, () => initial);
}

export function rangeQuery(range: SalesRange): string {
  return new URLSearchParams(
    range.name === "custom" ? { start_date: range.start, end_date: range.end } : { range: range.name },
  ).toString();
}

export function isValidCustomRange(start: string, end: string): boolean {
  const days = (Date.parse(end) - Date.parse(start)) / 86_400_000;
  return days >= 0 && days < 366; // NaN fails both comparisons
}
