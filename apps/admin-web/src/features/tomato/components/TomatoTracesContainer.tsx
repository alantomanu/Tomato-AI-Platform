"use client";

import { useTranslations } from "next-intl";
import { AdminPageContainer } from "@/components/layout/AdminPageContainer";
import { TomatoTracesView } from "@/features/tomato/components/TomatoTracesView";

export function TomatoTracesContainer() {
  const t = useTranslations("tomato");
  const tCommon = useTranslations("common");
  return (
    <AdminPageContainer
      fillMainHeight
      denseHeader
      title={tCommon("page_traces")}
      description={t("traces_description")}
    >
      <TomatoTracesView />
    </AdminPageContainer>
  );
}
