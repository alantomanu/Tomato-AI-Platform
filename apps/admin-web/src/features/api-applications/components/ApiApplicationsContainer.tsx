"use client";

import { useTranslations } from "next-intl";
import { AdminPageContainer } from "@/components/layout/AdminPageContainer";
import { ApiApplicationsView } from "@/features/api-applications/components/ApiApplicationsView";
import { useApiApplicationsController } from "@/features/api-applications/hooks/useApiApplicationsController";

function ApiApplicationsWithSession() {
  const t = useTranslations("api_applications");
  const tCommon = useTranslations("common");
  const controller = useApiApplicationsController();

  return (
    <AdminPageContainer
      fillMainHeight
      denseHeader
      title={tCommon("page_applications")}
      description={t("page_description")}
    >
      <ApiApplicationsView controller={controller} />
    </AdminPageContainer>
  );
}

export function ApiApplicationsContainer() {
  return <ApiApplicationsWithSession />;
}
