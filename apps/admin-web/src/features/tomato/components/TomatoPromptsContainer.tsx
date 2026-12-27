"use client";

import { useTranslations } from "next-intl";
import { AdminPageContainer } from "@/components/layout/AdminPageContainer";
import { TomatoPromptsView } from "@/features/tomato/components/TomatoPromptsView";

export function TomatoPromptsContainer() {
  const t = useTranslations("tomato");
  const tCommon = useTranslations("common");
  return (
    <AdminPageContainer
      fillMainHeight
      denseHeader
      title={tCommon("page_prompts")}
      description={t("prompts_description")}
    >
      <TomatoPromptsView />
    </AdminPageContainer>
  );
}
