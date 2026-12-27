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
import { useMemo } from "react";
import { TomatoUsageFilters } from "@/features/tomato/components/TomatoUsageFilters";
import { useTomatoUsageController } from "@/features/tomato/hooks/useTomatoUsageController";
import type { TomatoUsageRow } from "@/features/tomato/types/tomato";

const CELL = "px-3 py-2";

function parseInr(value: string): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatInr(value: number): string {
  return value.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 6,
  });
}

function tokenCount(value: number | undefined): number {
  return Number.isFinite(value) ? Number(value) : 0;
}

function visibleOutput(row: TomatoUsageRow): number {
  if (row.visible_output_tokens !== undefined) {
    return tokenCount(row.visible_output_tokens);
  }
  return Math.max(tokenCount(row.output_tokens) - tokenCount(row.thinking_tokens), 0);
}

function usageTotals(rows: TomatoUsageRow[]) {
  return rows.reduce(
    (acc, row) => ({
      input: acc.input + tokenCount(row.input_tokens),
      output: acc.output + visibleOutput(row),
      thinking: acc.thinking + tokenCount(row.thinking_tokens),
      tokens: acc.tokens + row.total_tokens,
      spend: acc.spend + parseInr(row.total_cost_inr),
    }),
    { input: 0, output: 0, thinking: 0, tokens: 0, spend: 0 },
  );
}

export function TomatoUsageView() {
  const t = useTranslations("tomato");
  const controller = useTomatoUsageController();
  const teamNameById = useMemo(() => {
    return new Map(controller.teams.map((team) => [team.id, team.name]));
  }, [controller.teams]);
  const totals = useMemo(() => usageTotals(controller.rows), [controller.rows]);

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
    <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-hidden">
      <dl className="flex shrink-0 gap-2 overflow-x-auto pb-0.5 xl:grid xl:grid-cols-6 xl:overflow-visible">
        <SummaryCard label={t("total_spend")} value={formatInr(totals.spend)} />
        <SummaryCard label={t("input_tokens")} value={totals.input.toLocaleString("en-IN")} />
        <SummaryCard label={t("output_tokens")} value={totals.output.toLocaleString("en-IN")} />
        <SummaryCard label={t("thinking_tokens")} value={totals.thinking.toLocaleString("en-IN")} />
        <SummaryCard label={t("total_tokens")} value={totals.tokens.toLocaleString("en-IN")} />
        <SummaryCard label={t("usage_records")} value={String(controller.rows.length)} />
      </dl>
      <TomatoUsageFilters
        search={controller.search}
        teamId={controller.teamId}
        usageSource={controller.usageSource}
        sort={controller.sort}
        teams={controller.teams}
        hasFilters={controller.hasFilters}
        onSearchChange={controller.setSearch}
        onTeamChange={controller.setTeamId}
        onUsageSourceChange={controller.setUsageSource}
        onSortChange={controller.setSort}
        onClear={controller.clearFilters}
      />
      {controller.rows.length === 0 ? (
        <EmptyState
          title={controller.hasFilters ? t("no_matching_usage") : t("empty_usage")}
          description={t("usage_description")}
        />
      ) : (
        <section className="flex min-h-0 flex-1 flex-col gap-1.5">
          <h2 className="shrink-0 text-xs font-semibold uppercase tracking-wide text-onSurfaceVariant">
            {t("usage_ledger")}
          </h2>
          <DataTableScroll className="min-h-0">
            <DataTable>
              <DataTableHead>
                <tr>
                  <DataTableTh className={CELL}>{t("team")}</DataTableTh>
                  <DataTableTh className={CELL}>{t("input_tokens")}</DataTableTh>
                  <DataTableTh className={CELL}>{t("output_tokens")}</DataTableTh>
                  <DataTableTh className={CELL}>{t("thinking_tokens")}</DataTableTh>
                  <DataTableTh className={CELL}>{t("total_tokens")}</DataTableTh>
                  <DataTableTh className={CELL}>{t("spend")}</DataTableTh>
                  <DataTableTh className={CELL}>{t("usage_source")}</DataTableTh>
                </tr>
              </DataTableHead>
              <DataTableBody>
                {controller.rows.map((row) => (
                  <DataTableRow key={row.id}>
                    <DataTableTd className={CELL}>
                      {row.team_name ?? teamNameById.get(row.team_id) ?? row.team_id}
                    </DataTableTd>
                    <DataTableTd className={CELL}>
                      {tokenCount(row.input_tokens).toLocaleString("en-IN")}
                    </DataTableTd>
                    <DataTableTd className={CELL}>{visibleOutput(row).toLocaleString("en-IN")}</DataTableTd>
                    <DataTableTd className={CELL}>
                      {tokenCount(row.thinking_tokens).toLocaleString("en-IN")}
                    </DataTableTd>
                    <DataTableTd className={CELL}>{row.total_tokens.toLocaleString("en-IN")}</DataTableTd>
                    <DataTableTd className={CELL}>{formatInr(parseInr(row.total_cost_inr))}</DataTableTd>
                    <DataTableTd className={CELL}>{row.usage_source}</DataTableTd>
                  </DataTableRow>
                ))}
              </DataTableBody>
            </DataTable>
          </DataTableScroll>
        </section>
      )}
    </div>
  );
}

function SummaryCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-[7.75rem] shrink-0 rounded-lg border border-outlineVariant bg-surfaceLow px-3 py-2 xl:min-w-0">
      <dt className="truncate text-xs text-onSurfaceVariant">{label}</dt>
      <dd className="mt-0.5 text-base font-semibold tabular-nums text-onSurface">{value}</dd>
    </div>
  );
}
