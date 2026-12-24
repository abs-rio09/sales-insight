"use client";

import Link from "next/link";
import { Panel } from "@/components/dashboard/feedback";
import { useI18n } from "@/lib/i18n";

export function WorkspaceReady() {
  const { t } = useI18n();
  return (
    <Panel title={t("workspaceReady")}>
      <Link href="/dashboard" className="font-semibold text-primary underline">{t("openDashboard")}</Link>
    </Panel>
  );
}
