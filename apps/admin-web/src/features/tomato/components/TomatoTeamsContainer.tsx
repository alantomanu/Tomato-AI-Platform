"use client";

import { useTranslations } from "next-intl";
import { AdminPageContainer } from "@/components/layout/AdminPageContainer";
import { TomatoTeamsView } from "@/features/tomato/components/TomatoTeamsView";
import { useTomatoTeamsController } from "@/features/tomato/hooks/useTomatoTeamsController";

export function TomatoTeamsContainer() {
  const t = useTranslations("tomato");
  const tCommon = useTranslations("common");
  const controller = useTomatoTeamsController();

  return (
    <AdminPageContainer
      fillMainHeight
      denseHeader
      title={tCommon("page_teams")}
      description={t("teams_description")}
    >
      <TomatoTeamsView controller={controller} />
    </AdminPageContainer>
  );
}
