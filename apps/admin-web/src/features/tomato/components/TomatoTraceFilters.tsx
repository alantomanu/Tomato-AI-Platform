"use client";

import { Button, Input, Select } from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { useState } from "react";
import type { TomatoTeam } from "@/features/tomato/types/tomato";

interface TomatoTraceFiltersProps {
  search: string;
  teamId: string;
  provider: string;
  status: string;
  cacheHit: string;
  fallback: string;
  sort: string;
  teams: TomatoTeam[];
  hasFilters: boolean;
  onSearchChange: (value: string) => void;
  onTeamChange: (value: string) => void;
  onProviderChange: (value: string) => void;
  onStatusChange: (value: string) => void;
  onCacheHitChange: (value: string) => void;
  onFallbackChange: (value: string) => void;
  onSortChange: (value: string) => void;
  onClear: () => void;
}

export function TomatoTraceFilters({
  search,
  teamId,
  provider,
  status,
  cacheHit,
  fallback,
  sort,
  teams,
  hasFilters,
  onSearchChange,
  onTeamChange,
  onProviderChange,
  onStatusChange,
  onCacheHitChange,
  onFallbackChange,
  onSortChange,
  onClear,
}: TomatoTraceFiltersProps) {
  const t = useTranslations("tomato");
  const extraActive = Boolean(teamId || provider || status || cacheHit || fallback);
  const [extraOpen, setExtraOpen] = useState(extraActive);
  const showExtra = extraOpen || extraActive;

  return (
    <div className="flex shrink-0 flex-col gap-3">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="flex min-w-0 flex-col gap-1 text-sm">
          <span>{t("search_traces")}</span>
          <Input
            value={search}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder={t("search_traces_placeholder")}
          />
        </label>
        <Select label={t("sort_traces")} value={sort} onChange={(event) => onSortChange(event.target.value)}>
          <option value="newest">{t("sort_newest")}</option>
          <option value="oldest">{t("sort_oldest")}</option>
          <option value="latency_desc">{t("sort_latency_desc")}</option>
          <option value="latency_asc">{t("sort_latency_asc")}</option>
          <option value="cost_desc">{t("sort_cost_desc")}</option>
          <option value="tokens_desc">{t("sort_tokens_desc")}</option>
        </Select>
      </div>
      <div
        className={
          showExtra
            ? "grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5"
            : "hidden grid-cols-1 gap-3 sm:grid-cols-2 xl:grid xl:grid-cols-5"
        }
      >
        <Select label={t("team")} value={teamId} onChange={(event) => onTeamChange(event.target.value)}>
          <option value="">{t("filter_all")}</option>
          {teams.map((team) => (
            <option key={team.id} value={team.id}>
              {team.name}
            </option>
          ))}
        </Select>
        <Select
          label={t("provider")}
          value={provider}
          onChange={(event) => onProviderChange(event.target.value)}
        >
          <option value="">{t("filter_all")}</option>
          <option value="gemini">{t("provider_gemini")}</option>
          <option value="groq">{t("provider_groq")}</option>
        </Select>
        <Select label={t("status")} value={status} onChange={(event) => onStatusChange(event.target.value)}>
          <option value="">{t("filter_all")}</option>
          <option value="success">{t("status_success")}</option>
          <option value="failed">{t("status_failed")}</option>
          <option value="partial">{t("status_partial")}</option>
        </Select>
        <Select
          label={t("cache_hit")}
          value={cacheHit}
          onChange={(event) => onCacheHitChange(event.target.value)}
        >
          <option value="">{t("filter_all")}</option>
          <option value="true">{t("yes")}</option>
          <option value="false">{t("no")}</option>
        </Select>
        <Select
          label={t("fallback")}
          value={fallback}
          onChange={(event) => onFallbackChange(event.target.value)}
        >
          <option value="">{t("filter_all")}</option>
          <option value="true">{t("yes")}</option>
          <option value="false">{t("no")}</option>
        </Select>
      </div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Button
          type="button"
          variant="outline"
          className="w-full sm:w-auto xl:hidden"
          aria-expanded={showExtra}
          disabled={extraActive}
          onClick={() => setExtraOpen((open) => !open)}
        >
          {showExtra ? t("hide_filters") : t("show_filters")}
        </Button>
        <Button
          type="button"
          variant="outline"
          className="w-full sm:w-auto"
          onClick={onClear}
          disabled={!hasFilters && sort === "newest"}
        >
          {t("clear_filters")}
        </Button>
      </div>
    </div>
  );
}
