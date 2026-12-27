"use client";

import { useTranslations } from "next-intl";
import { AdminPageContainer } from "@/components/layout/AdminPageContainer";
import { TomatoUsageView } from "@/features/tomato/components/TomatoUsageView";

export function TomatoUsageContainer() {
  const t = useTranslations("tomato");
  const tCommon = useTranslations("common");
  return (
    <AdminPageContainer
      fillMainHeight
      denseHeader
      title={tCommon("page_usage")}
      description={t("usage_description")}
    >
      <TomatoUsageView />
    </AdminPageContainer>
  );
}
