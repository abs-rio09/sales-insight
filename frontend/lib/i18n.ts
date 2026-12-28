"use client";

import { useSyncExternalStore } from "react";
import { messages, type Locale, type MessageKey } from "@/lib/messages";

const STORAGE_KEY = "si-locale"; // A display preference only; never account or sales data.
const listeners = new Set<() => void>();
let current: Locale | null = null;

function read(): Locale {
  if (current === null) {
    try {
      current = window.localStorage.getItem(STORAGE_KEY) === "en" ? "en" : "bn";
    } catch {
      current = "bn";
    }
  }
  return current;
}

export function setLocale(locale: Locale): void {
  current = locale;
  try {
    window.localStorage.setItem(STORAGE_KEY, locale);
  } catch {
    // Storage may be blocked; the choice still applies to this tab.
  }
  listeners.forEach((notify) => notify());
}

function subscribe(notify: () => void) {
  listeners.add(notify);
  return () => {
    listeners.delete(notify);
  };
}

export type Translate = (key: MessageKey, values?: Record<string, string | number>) => string;

export function translate(locale: Locale, key: MessageKey, values: Record<string, string | number> = {}): string {
  return messages[locale][key].replace(/\{(\w+)\}/g, (match, name: string) => String(values[name] ?? match));
}

export function useI18n() {
  const locale = useSyncExternalStore(subscribe, read, () => "bn" as const);
  const t: Translate = (key, values) => translate(locale, key, values);
  return { locale, t, format: formatters[locale] };
}

function createFormatters(tag: string) {
  const money = new Intl.NumberFormat(tag, { style: "currency", currency: "BDT", currencyDisplay: "narrowSymbol" });
  const compact = new Intl.NumberFormat(tag, { notation: "compact", maximumFractionDigits: 1 });
  const integer = new Intl.NumberFormat(tag, { maximumFractionDigits: 0 });
  const decimal = new Intl.NumberFormat(tag, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  // Business dates have no time zone, so UTC on both sides keeps the calendar day.
  const day = new Intl.DateTimeFormat(tag, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  const shortDay = new Intl.DateTimeFormat(tag, { day: "numeric", month: "short", timeZone: "UTC" });
  const month = new Intl.DateTimeFormat(tag, { month: "short", year: "numeric", timeZone: "UTC" });
  const weekday = new Intl.DateTimeFormat(tag, { weekday: "short", timeZone: "UTC" });
  const hour = new Intl.DateTimeFormat(tag, { hour: "numeric", timeZone: "UTC" });
  const moment = new Intl.DateTimeFormat(tag, { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Dhaka" });
  const utc = (value: string) => new Date(`${value}T00:00:00Z`);
  return {
    /** Decimal strings are formatted exactly, without passing through a float. */
    money: (value: string) => money.format(value as `${number}`),
    compact: (value: number) => compact.format(value),
    integer: (value: number) => integer.format(value),
    decimal: (value: string) => decimal.format(value as `${number}`),
    day: (value: string) => day.format(utc(value)),
    shortDay: (value: string) => shortDay.format(utc(value)),
    month: (value: string) => month.format(utc(value)),
    weekday: (value: number) => weekday.format(new Date(Date.UTC(2024, 0, 1 + value))), // 1 January 2024 was a Monday
    hour: (value: number) => hour.format(new Date(Date.UTC(2024, 0, 1, value))),
    moment: (value: string) => moment.format(new Date(value)),
  };
}

export type Format = ReturnType<typeof createFormatters>;
export const formatters: Record<Locale, Format> = { bn: createFormatters("bn-BD"), en: createFormatters("en-IN") };
