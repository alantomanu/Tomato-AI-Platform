"use client";

import { useTranslations } from "next-intl";
import { useCallback, useEffect, useMemo, useState } from "react";
import { fetchTomatoTeams, fetchTomatoUsage } from "@/features/tomato/services/tomatoService";
import type { TomatoTeam, TomatoUsageRow } from "@/features/tomato/types/tomato";

const SEARCH_DEBOUNCE_MS = 250;

export function useTomatoUsageController() {
  const t = useTranslations("tomato");
  const [rows, setRows] = useState<TomatoUsageRow[]>([]);
  const [teams, setTeams] = useState<TomatoTeam[]>([]);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [teamId, setTeamId] = useState("");
  const [usageSource, setUsageSource] = useState("");
  const [sort, setSort] = useState("newest");
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedSearch(search.trim()), SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [search]);

  const hasFilters = useMemo(() => {
    return Boolean(debouncedSearch || teamId || usageSource);
  }, [debouncedSearch, teamId, usageSource]);

  const reload = useCallback(async () => {
    setErrorMessage(null);
    try {
      const [usage, teamRows] = await Promise.all([
        fetchTomatoUsage({
          q: debouncedSearch,
          team_id: teamId,
          usage_source: usageSource,
          sort,
        }),
        fetchTomatoTeams(),
      ]);
      setRows(usage);
      setTeams(teamRows);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("load_error"));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, sort, t, teamId, usageSource]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const clearFilters = () => {
    setSearch("");
    setDebouncedSearch("");
    setTeamId("");
    setUsageSource("");
    setSort("newest");
  };

  return {
    rows,
    teams,
    search,
    setSearch,
    teamId,
    setTeamId,
    usageSource,
    setUsageSource,
    sort,
    setSort,
    isLoading,
    errorMessage,
    hasFilters,
    clearFilters,
  };
}
