"use client";

import { Button, Input, Select } from "@fsdp/ui";
import { useTranslations } from "next-intl";
import type { TomatoTeam } from "@/features/tomato/types/tomato";

interface TomatoUsageFiltersProps {
  search: string;
  teamId: string;
  usageSource: string;
  sort: string;
  teams: TomatoTeam[];
  hasFilters: boolean;
  onSearchChange: (value: string) => void;
  onTeamChange: (value: string) => void;
  onUsageSourceChange: (value: string) => void;
  onSortChange: (value: string) => void;
  onClear: () => void;
}

export function TomatoUsageFilters({
  search,
  teamId,
  usageSource,
  sort,
  teams,
  hasFilters,
  onSearchChange,
  onTeamChange,
  onUsageSourceChange,
  onSortChange,
  onClear,
}: TomatoUsageFiltersProps) {
  const t = useTranslations("tomato");

  return (
    <div className="grid shrink-0 grid-cols-2 gap-2 md:flex md:flex-row md:flex-wrap md:items-center lg:flex-nowrap">
      <label className="col-span-2 min-w-0 md:min-w-[10rem] md:flex-1">
        <span className="sr-only">{t("search_usage")}</span>
        <Input
          value={search}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder={t("search_usage_placeholder")}
          aria-label={t("search_usage")}
        />
      </label>
      <Select
        label={t("team")}
        hideLabelVisually
        className="w-full max-w-none md:w-40 md:max-w-[360px]"
        value={teamId}
        onChange={(event) => onTeamChange(event.target.value)}
      >
        <option value="">{t("filter_all")}</option>
        {teams.map((team) => (
          <option key={team.id} value={team.id}>
            {team.name === team.slug ? team.name : `${team.name} (${team.slug})`}
          </option>
        ))}
      </Select>
      <Select
        label={t("usage_source")}
        hideLabelVisually
        className="w-full max-w-none md:w-44 md:max-w-[360px]"
        value={usageSource}
        onChange={(event) => onUsageSourceChange(event.target.value)}
      >
        <option value="">{t("filter_all")}</option>
        <option value="provider_reported">{t("usage_source_provider")}</option>
        <option value="estimated">{t("usage_source_estimated")}</option>
      </Select>
      <Select
        label={t("sort_usage")}
        hideLabelVisually
        className="w-full max-w-none md:w-48 md:max-w-[360px]"
        value={sort}
        onChange={(event) => onSortChange(event.target.value)}
      >
        <option value="newest">{t("sort_newest")}</option>
        <option value="oldest">{t("sort_oldest")}</option>
        <option value="tokens_desc">{t("sort_tokens_desc")}</option>
        <option value="tokens_asc">{t("sort_tokens_asc")}</option>
        <option value="spend_desc">{t("sort_spend_desc")}</option>
        <option value="spend_asc">{t("sort_spend_asc")}</option>
      </Select>
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="col-span-2 w-fit shrink-0 justify-self-start md:col-auto"
        onClick={onClear}
        disabled={!hasFilters && sort === "newest"}
      >
        {t("clear_filters")}
      </Button>
    </div>
  );
}
