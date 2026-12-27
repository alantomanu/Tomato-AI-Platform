"use client";

import {
  DataTable,
  DataTableBody,
  DataTableHead,
  DataTableRow,
  DataTableScroll,
  DataTableTd,
  DataTableTh,
  EmptyState,
  Spinner,
} from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { TomatoTraceFilters } from "@/features/tomato/components/TomatoTraceFilters";
import { useTomatoTracesController } from "@/features/tomato/hooks/useTomatoTracesController";

export function TomatoTracesView() {
  const t = useTranslations("tomato");
  const controller = useTomatoTracesController();

  if (controller.isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-onSurfaceVariant">
        <Spinner />
        {t("loading")}
      </div>
    );
  }
  if (controller.errorMessage) {
    return (
      <p className="text-sm text-error" role="alert">
        {controller.errorMessage}
      </p>
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto">
      <TomatoTraceFilters
        search={controller.search}
        teamId={controller.teamId}
        provider={controller.provider}
        status={controller.status}
        cacheHit={controller.cacheHit}
        fallback={controller.fallback}
        sort={controller.sort}
        teams={controller.teams}
        hasFilters={controller.hasFilters}
        onSearchChange={controller.setSearch}
        onTeamChange={controller.setTeamId}
        onProviderChange={controller.setProvider}
        onStatusChange={controller.setStatus}
        onCacheHitChange={controller.setCacheHit}
        onFallbackChange={controller.setFallback}
        onSortChange={controller.setSort}
        onClear={controller.clearFilters}
      />
      {controller.rows.length === 0 ? (
        <EmptyState
          title={controller.hasFilters ? t("no_matching_traces") : t("empty_traces")}
          description={t("traces_description")}
        />
      ) : (
        <DataTableScroll className="min-h-[14rem]">
          <DataTable className="min-w-[720px]">
            <DataTableHead>
              <tr>
                <DataTableTh>{t("request_id")}</DataTableTh>
                <DataTableTh>{t("provider")}</DataTableTh>
                <DataTableTh>{t("model")}</DataTableTh>
                <DataTableTh>{t("status")}</DataTableTh>
                <DataTableTh>{t("latency")}</DataTableTh>
                <DataTableTh>{t("tokens")}</DataTableTh>
                <DataTableTh>{t("cost")}</DataTableTh>
                <DataTableTh>{t("cache_hit")}</DataTableTh>
                <DataTableTh>{t("fallback")}</DataTableTh>
              </tr>
            </DataTableHead>
            <DataTableBody>
              {controller.rows.map((row) => (
                <DataTableRow key={row.id}>
                  <DataTableTd className="font-mono text-xs">{row.request_id}</DataTableTd>
                  <DataTableTd>{row.provider ?? "—"}</DataTableTd>
                  <DataTableTd>{row.requested_model}</DataTableTd>
                  <DataTableTd>{row.status}</DataTableTd>
                  <DataTableTd>{row.latency_ms ?? "—"}</DataTableTd>
                  <DataTableTd>{row.tokens ?? 0}</DataTableTd>
                  <DataTableTd>{row.cost_inr ?? "0"}</DataTableTd>
                  <DataTableTd>{row.cache_hit ? t("yes") : t("no")}</DataTableTd>
                  <DataTableTd>{row.fallback ? t("yes") : t("no")}</DataTableTd>
                </DataTableRow>
              ))}
            </DataTableBody>
          </DataTable>
        </DataTableScroll>
      )}
    </div>
  );
}
