"use client";

import { useTranslations } from "next-intl";
import { useCallback, useEffect, useMemo, useState } from "react";
import { fetchTomatoTeams, fetchTomatoTraces } from "@/features/tomato/services/tomatoService";
import type { TomatoTeam, TomatoTrace } from "@/features/tomato/types/tomato";

const SEARCH_DEBOUNCE_MS = 250;

export function useTomatoTracesController() {
  const t = useTranslations("tomato");
  const [rows, setRows] = useState<TomatoTrace[]>([]);
  const [teams, setTeams] = useState<TomatoTeam[]>([]);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [teamId, setTeamId] = useState("");
  const [provider, setProvider] = useState("");
  const [status, setStatus] = useState("");
  const [cacheHit, setCacheHit] = useState("");
  const [fallback, setFallback] = useState("");
  const [sort, setSort] = useState("newest");
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedSearch(search.trim()), SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [search]);

  const hasFilters = useMemo(() => {
    return Boolean(debouncedSearch || teamId || provider || status || cacheHit || fallback);
  }, [cacheHit, debouncedSearch, fallback, provider, status, teamId]);

  const reload = useCallback(async () => {
    setErrorMessage(null);
    try {
      const [traces, teamRows] = await Promise.all([
        fetchTomatoTraces({
          q: debouncedSearch,
          team_id: teamId,
          provider,
          status,
          cache_hit: cacheHit === "" ? undefined : cacheHit === "true",
          fallback: fallback === "" ? undefined : fallback === "true",
          sort,
        }),
        fetchTomatoTeams(),
      ]);
      setRows(traces);
      setTeams(teamRows);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("load_error"));
    } finally {
      setIsLoading(false);
    }
  }, [cacheHit, debouncedSearch, fallback, provider, sort, status, t, teamId]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const clearFilters = () => {
    setSearch("");
    setDebouncedSearch("");
    setTeamId("");
    setProvider("");
    setStatus("");
    setCacheHit("");
    setFallback("");
    setSort("newest");
  };

  return {
    rows,
    teams,
    search,
    setSearch,
    teamId,
    setTeamId,
    provider,
    setProvider,
    status,
    setStatus,
    cacheHit,
    setCacheHit,
    fallback,
    setFallback,
    sort,
    setSort,
    isLoading,
    errorMessage,
    hasFilters,
    clearFilters,
  };
}
