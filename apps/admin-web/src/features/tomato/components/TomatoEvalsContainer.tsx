"use client";

import { useTranslations } from "next-intl";
import { AdminPageContainer } from "@/components/layout/AdminPageContainer";
import { TomatoEvalsView } from "@/features/tomato/components/TomatoEvalsView";

export function TomatoEvalsContainer() {
  const t = useTranslations("tomato");
  const tCommon = useTranslations("common");
  return (
    <AdminPageContainer
      fillMainHeight
      denseHeader
      title={tCommon("page_evals")}
      description={t("evals_description")}
    >
      <TomatoEvalsView />
    </AdminPageContainer>
  );
}
