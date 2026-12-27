"use client";

import { Badge, Button, EmptyState, Input, Select, Spinner, Textarea } from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  addTomatoPromptVersion,
  createTomatoPrompt,
  fetchTomatoPrompts,
  fetchTomatoTeams,
  promoteTomatoPrompt,
} from "@/features/tomato/services/tomatoService";
import type { TomatoPrompt, TomatoTeam } from "@/features/tomato/types/tomato";

function liveVersion(prompt: TomatoPrompt) {
  return prompt.versions.find((version) => version.id === prompt.active_version_id) ?? prompt.versions[0] ?? null;
}

export function TomatoPromptsView() {
  const t = useTranslations("tomato");
  const [teams, setTeams] = useState<TomatoTeam[]>([]);
  const [prompts, setPrompts] = useState<TomatoPrompt[]>([]);
  const [teamId, setTeamId] = useState("");
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [systemPrompt, setSystemPrompt] = useState("You are a helpful assistant.");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isMutating, setIsMutating] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const reload = useCallback(async (showSpinner = false) => {
    if (showSpinner) {
      setIsLoading(true);
    }
    try {
      const [teamRows, promptRows] = await Promise.all([fetchTomatoTeams(), fetchTomatoPrompts()]);
      setTeams(teamRows);
      setPrompts(promptRows);
      setTeamId((current) => {
        if (current && teamRows.some((team) => team.id === current)) {
          return current;
        }
        return (
          teamRows.find((team) => promptRows.some((prompt) => prompt.team_id === team.id))?.id ||
          teamRows[0]?.id ||
          ""
        );
      });
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("load_error"));
    } finally {
      setIsLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void reload(true);
  }, [reload]);

  const teamPrompts = useMemo(
    () => (teamId ? prompts.filter((prompt) => prompt.team_id === teamId) : prompts),
    [prompts, teamId],
  );

  const selected = useMemo(
    () => teamPrompts.find((row) => row.id === selectedId) ?? null,
    [teamPrompts, selectedId],
  );

  useEffect(() => {
    if (teamPrompts.length === 0) {
      setSelectedId(null);
      return;
    }
    if (!selectedId || !teamPrompts.some((prompt) => prompt.id === selectedId)) {
      setSelectedId(teamPrompts[0]?.id ?? null);
    }
  }, [selectedId, teamPrompts]);

  useEffect(() => {
    if (!selected) {
      return;
    }
    const current = liveVersion(selected);
    setSystemPrompt(current?.system_prompt || "You are a helpful assistant.");
  }, [selected]);

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-onSurfaceVariant">
        <Spinner />
        {t("loading")}
      </div>
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      {errorMessage ? (
        <p className="text-sm text-error" role="alert">
          {errorMessage}
        </p>
      ) : null}
      {successMessage ? (
        <p className="text-sm text-onSurface" role="status">
          {successMessage}
        </p>
      ) : null}

      <form
        className="grid shrink-0 grid-cols-1 gap-3 sm:grid-cols-2"
        onSubmit={(event) => {
          event.preventDefault();
          if (!teamId) {
            setErrorMessage(t("select_team"));
            return;
          }
          setIsMutating(true);
          setErrorMessage(null);
          void createTomatoPrompt({ team_id: teamId, name, slug })
            .then(() => {
              setName("");
              setSlug("");
              setSuccessMessage(t("prompt_created"));
              return reload();
            })
            .catch((error: unknown) => {
              setErrorMessage(error instanceof Error ? error.message : t("load_error"));
            })
            .finally(() => setIsMutating(false));
        }}
      >
        <Select
          className="sm:col-span-2"
          label={t("teams_title")}
          value={teamId}
          onChange={(event) => setTeamId(event.target.value)}
        >
          {teams.map((team) => (
            <option key={team.id} value={team.id}>
              {team.name} · {team.slug}
            </option>
          ))}
        </Select>
        <label className="flex flex-col gap-1 text-sm">
          <span>{t("prompt_name")}</span>
          <Input value={name} onChange={(event) => setName(event.target.value)} />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span>{t("prompt_slug")}</span>
          <Input value={slug} onChange={(event) => setSlug(event.target.value)} />
        </label>
        <Button type="submit" className="w-full sm:col-span-2 sm:w-auto" disabled={isMutating}>
          {t("create_prompt")}
        </Button>
      </form>

      {teamPrompts.length === 0 ? (
        <EmptyState title={t("empty_prompts")} description={t("prompts_description")} />
      ) : (
        <div className="grid min-h-0 flex-1 grid-cols-1 grid-rows-[auto_minmax(12rem,1fr)] gap-4 lg:grid-cols-[minmax(0,18rem)_minmax(0,1fr)] lg:grid-rows-1">
          <ul
            aria-label={t("prompt_list")}
            className="h-48 min-h-0 space-y-2 overflow-y-auto overflow-x-hidden lg:h-auto lg:min-h-0"
          >
            {teamPrompts.map((prompt) => (
              <li key={prompt.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(prompt.id)}
                  className={`min-h-12 w-full rounded-lg border px-3 py-2 text-left text-sm ${
                    selectedId === prompt.id
                      ? "border-primary-600 bg-primary-50"
                      : "border-outlineVariant bg-surfaceLow"
                  }`}
                >
                  <span className="block font-medium text-onSurface">{prompt.name}</span>
                  <span className="block text-onSurfaceVariant">{prompt.slug}</span>
                </button>
              </li>
            ))}
          </ul>
          {selected ? (
            <section
              aria-label={t("prompt_details")}
              className="min-h-0 space-y-4 overflow-y-auto overflow-x-hidden rounded-xl border border-outlineVariant bg-surfaceLow p-4"
            >
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-semibold text-onSurface">{selected.name}</h2>
                <Badge variant="neutral">{selected.slug}</Badge>
              </div>
              <label className="flex flex-col gap-1 text-sm">
                <span>{t("system_prompt")}</span>
                <Textarea
                  value={systemPrompt}
                  onChange={(event) => setSystemPrompt(event.target.value)}
                  rows={6}
                />
              </label>
              <Button
                type="button"
                className="w-full sm:w-auto"
                disabled={isMutating}
                onClick={() => {
                  setIsMutating(true);
                  setErrorMessage(null);
                  void addTomatoPromptVersion(selected.id, { system_prompt: systemPrompt })
                    .then(() => {
                      setSuccessMessage(t("version_added"));
                      return reload();
                    })
                    .catch((error: unknown) => {
                      setErrorMessage(error instanceof Error ? error.message : t("load_error"));
                    })
                    .finally(() => setIsMutating(false));
                }}
              >
                {t("add_version")}
              </Button>
              <div>
                <h3 className="text-sm font-semibold text-onSurface">{t("version_history")}</h3>
                <ul className="mt-2 space-y-2 text-sm">
                  {selected.versions.map((version) => {
                    const isLive = version.id === selected.active_version_id;
                    return (
                      <li
                        key={version.id}
                        className="flex flex-col gap-2 rounded-lg border border-outlineVariant px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <span className="flex flex-wrap items-center gap-2">
                          v{version.version_number} · {version.status}
                          {isLive ? <Badge variant="success">{t("live_version")}</Badge> : null}
                        </span>
                        <Button
                          type="button"
                          variant="outline"
                          disabled={isMutating || isLive}
                          onClick={() => {
                            setIsMutating(true);
                            setErrorMessage(null);
                            void promoteTomatoPrompt(selected.id, version.id)
                              .then(() => {
                                setSuccessMessage(t("version_promoted"));
                                return reload();
                              })
                              .catch((error: unknown) => {
                                setErrorMessage(error instanceof Error ? error.message : t("load_error"));
                              })
                              .finally(() => setIsMutating(false));
                          }}
                        >
                          {t("promote")}
                        </Button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            </section>
          ) : null}
        </div>
      )}
    </div>
  );
}
