"use client";

import { useCallback, useEffect, useState } from "react";
import type { TomatoApiKey, TomatoTeam } from "@/features/tomato/types/tomato";
import {
  createTomatoKey,
  createTomatoTeam,
  fetchTomatoKeys,
  fetchTomatoTeams,
  revokeTomatoKey,
  updateTomatoGuardrails,
  updateTomatoLimits,
  updateTomatoRouting,
  updateTomatoTeam,
} from "@/features/tomato/services/tomatoService";

export function useTomatoTeamsController() {
  const [teams, setTeams] = useState<TomatoTeam[]>([]);
  const [selectedTeamId, setSelectedTeamId] = useState<string | null>(null);
  const [keys, setKeys] = useState<TomatoApiKey[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isMutating, setIsMutating] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [flashMessage, setFlashMessage] = useState<string | null>(null);
  const [revealedKey, setRevealedKey] = useState<string | null>(null);
  const [teamName, setTeamName] = useState("");
  const [strategy, setStrategy] = useState("cheapest");
  const [rpm, setRpm] = useState("60");
  const [budgetInr, setBudgetInr] = useState("100");
  const [tokenLimit, setTokenLimit] = useState("100000");
  const [blockedTopics, setBlockedTopics] = useState("");
  const [revokeTarget, setRevokeTarget] = useState<TomatoApiKey | null>(null);

  const reloadTeams = useCallback(async () => {
    setErrorMessage(null);
    setIsLoading(true);
    try {
      const rows = await fetchTomatoTeams();
      setTeams(rows);
      setSelectedTeamId((current) => current ?? rows[0]?.id ?? null);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setIsLoading(false);
    }
  }, []);

  const reloadKeys = useCallback(async (teamId: string) => {
    try {
      setKeys(await fetchTomatoKeys(teamId));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Request failed");
    }
  }, []);

  useEffect(() => {
    void reloadTeams();
  }, [reloadTeams]);

  useEffect(() => {
    if (selectedTeamId) {
      void reloadKeys(selectedTeamId);
    } else {
      setKeys([]);
    }
  }, [reloadKeys, selectedTeamId]);

  const createTeam = useCallback(async () => {
    const name = teamName.trim();
    if (!name) {
      return;
    }
    setIsMutating(true);
    setErrorMessage(null);
    try {
      const created = await createTomatoTeam(name);
      setTeamName("");
      setFlashMessage(created.name);
      await reloadTeams();
      setSelectedTeamId(created.id);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setIsMutating(false);
    }
  }, [reloadTeams, teamName]);

  const issueKey = useCallback(async () => {
    if (!selectedTeamId) {
      return;
    }
    setIsMutating(true);
    try {
      const created = await createTomatoKey(selectedTeamId);
      setRevealedKey(created.api_key ?? null);
      await reloadKeys(selectedTeamId);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setIsMutating(false);
    }
  }, [reloadKeys, selectedTeamId]);

  const confirmRevoke = useCallback(async () => {
    if (!selectedTeamId || !revokeTarget) {
      return;
    }
    setIsMutating(true);
    try {
      await revokeTomatoKey(selectedTeamId, revokeTarget.id);
      setRevokeTarget(null);
      await reloadKeys(selectedTeamId);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setIsMutating(false);
    }
  }, [reloadKeys, revokeTarget, selectedTeamId]);

  const saveRouting = useCallback(async () => {
    if (!selectedTeamId) {
      return;
    }
    setIsMutating(true);
    try {
      await updateTomatoRouting(selectedTeamId, strategy);
      setFlashMessage(strategy);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setIsMutating(false);
    }
  }, [selectedTeamId, strategy]);

  const saveLimits = useCallback(async () => {
    if (!selectedTeamId) {
      return;
    }
    setIsMutating(true);
    try {
      await updateTomatoLimits(selectedTeamId, {
        rpm: Number(rpm),
        budget_inr: Number(budgetInr),
        token_limit: Number(tokenLimit),
      });
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setIsMutating(false);
    }
  }, [budgetInr, rpm, selectedTeamId, tokenLimit]);

  const saveGuardrails = useCallback(async () => {
    if (!selectedTeamId) {
      return;
    }
    setIsMutating(true);
    try {
      await updateTomatoGuardrails(selectedTeamId, {
        blocked_topics: blockedTopics
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
        cache_enabled: true,
      });
      setFlashMessage("saved");
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setIsMutating(false);
    }
  }, [blockedTopics, selectedTeamId]);

  const setTeamStatus = useCallback(
    async (teamId: string, status: string) => {
      setIsMutating(true);
      try {
        await updateTomatoTeam(teamId, { status });
        await reloadTeams();
      } catch (error) {
        setErrorMessage(error instanceof Error ? error.message : "Request failed");
      } finally {
        setIsMutating(false);
      }
    },
    [reloadTeams],
  );

  return {
    teams,
    selectedTeamId,
    setSelectedTeamId,
    keys,
    isLoading,
    isMutating,
    errorMessage,
    flashMessage,
    revealedKey,
    setRevealedKey,
    teamName,
    setTeamName,
    strategy,
    setStrategy,
    rpm,
    setRpm,
    budgetInr,
    setBudgetInr,
    tokenLimit,
    setTokenLimit,
    blockedTopics,
    setBlockedTopics,
    revokeTarget,
    setRevokeTarget,
    createTeam,
    issueKey,
    confirmRevoke,
    saveRouting,
    saveLimits,
    saveGuardrails,
    setTeamStatus,
    reloadTeams,
  };
}
