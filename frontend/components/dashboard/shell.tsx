"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { DashboardGate } from "@/components/dashboard/gate";
import { Button } from "@/components/ui/button";
import { setLocale, useI18n } from "@/lib/i18n";
import type { MessageKey } from "@/lib/messages";
import { signOut, useSignedIn } from "@/lib/session";
import { cn } from "@/lib/utils";

const links: { href: string; label: MessageKey }[] = [
  { href: "/dashboard", label: "overview" },
  { href: "/dashboard/sales", label: "salesDetail" },
  { href: "/dashboard/uploads", label: "uploads" },
];

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const { locale, t } = useI18n();
  const path = usePathname();
  const signedIn = useSignedIn();
  return (
    <div lang={locale} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <nav aria-label={t("dashboardNav")} className="flex flex-wrap gap-2">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              aria-current={path === link.href ? "page" : undefined}
              className={cn("rounded-lg px-3 py-2 text-sm font-semibold hover:bg-muted", path === link.href && "bg-muted text-primary")}
            >
              {t(link.label)}
            </Link>
          ))}
        </nav>
        <div className="flex flex-wrap items-center gap-3">
          <div role="group" aria-label={t("language")} className="flex rounded-lg border border-border bg-white p-1">
            {(["bn", "en"] as const).map((option) => (
              <button
                key={option}
                type="button"
                lang={option}
                aria-pressed={locale === option}
                onClick={() => setLocale(option)}
                className={cn("min-h-9 rounded-md px-3 text-sm font-semibold", locale === option && "bg-primary text-primary-foreground")}
              >
                {option === "bn" ? "বাংলা" : "English"}
              </button>
            ))}
          </div>
          {signedIn ? <Button variant="outline" onClick={() => void signOut()}>{t("signOut")}</Button> : null}
        </div>
      </div>
      <DashboardGate>{children}</DashboardGate>
    </div>
  );
}
