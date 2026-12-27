"use client";

import { useTranslations } from "next-intl";
import { AdminPageContainer } from "@/components/layout/AdminPageContainer";
import { DashboardView } from "@/features/dashboard/components/DashboardView";

export function DashboardContainer() {
  const t = useTranslations("dashboard");
  const tCommon = useTranslations("common");

  return (
    <AdminPageContainer
      fillMainHeight
      denseHeader
      title={tCommon("page_dashboard")}
      description={t("page_description")}
    >
      <DashboardView />
    </AdminPageContainer>
  );
}
