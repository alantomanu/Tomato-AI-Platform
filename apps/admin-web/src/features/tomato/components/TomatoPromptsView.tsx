"use client";

import { Button, EmptyState, Input, Spinner } from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useState } from "react";
import {
  addTomatoPromptVersion,
  createTomatoPrompt,
  fetchTomatoPrompts,
  fetchTomatoTeams,
  promoteTomatoPrompt,
} from "@/features/tomato/services/tomatoService";
import type { TomatoPrompt, TomatoTeam } from "@/features/tomato/types/tomato";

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
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setIsLoading(true);
    try {
      const [teamRows, promptRows] = await Promise.all([fetchTomatoTeams(), fetchTomatoPrompts()]);
      setTeams(teamRows);
      setPrompts(promptRows);
      setTeamId((current) => current || teamRows[0]?.id || "");
      setSelectedId((current) => current || promptRows[0]?.id || null);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("load_error"));
    } finally {
      setIsLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void reload();
  }, [reload]);

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-onSurfaceVariant">
        <Spinner />
        {t("loading")}
      </div>
    );
  }

  const selected = prompts.find((row) => row.id === selectedId) ?? null;

  return (
    <div className="space-y-6">
      {errorMessage ? (
        <p className="text-sm text-error" role="alert">
          {errorMessage}
        </p>
      ) : null}
      <form
        className="grid gap-3 sm:grid-cols-2"
        onSubmit={(event) => {
          event.preventDefault();
          if (!teamId) {
            setErrorMessage(t("select_team"));
            return;
          }
          void createTomatoPrompt({ team_id: teamId, name, slug }).then(() => reload());
        }}
      >
        <label className="flex flex-col gap-1 text-sm sm:col-span-2">
          <span>{t("teams_title")}</span>
          <select
            className="rounded-lg border border-outlineVariant bg-surface px-3 py-2"
            value={teamId}
            onChange={(event) => setTeamId(event.target.value)}
          >
            {teams.map((team) => (
              <option key={team.id} value={team.id}>
                {team.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span>{t("prompt_name")}</span>
          <Input value={name} onChange={(event) => setName(event.target.value)} />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span>{t("prompt_slug")}</span>
          <Input value={slug} onChange={(event) => setSlug(event.target.value)} />
        </label>
        <Button type="submit">{t("create_prompt")}</Button>
      </form>
      {prompts.length === 0 ? (
        <EmptyState title={t("empty_prompts")} description={t("prompts_description")} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,16rem)_1fr]">
          <ul className="space-y-2">
            {prompts.map((prompt) => (
              <li key={prompt.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(prompt.id)}
                  className="w-full rounded-lg border border-outlineVariant px-3 py-2 text-left text-sm"
                >
                  {prompt.name} · {prompt.slug}
                </button>
              </li>
            ))}
          </ul>
          {selected ? (
            <div className="space-y-3 rounded-xl border border-outlineVariant p-4">
              <label className="flex flex-col gap-1 text-sm">
                <span>{t("system_prompt")}</span>
                <Input
                  value={systemPrompt}
                  onChange={(event) => setSystemPrompt(event.target.value)}
                />
              </label>
              <Button
                type="button"
                onClick={() =>
                  void addTomatoPromptVersion(selected.id, { system_prompt: systemPrompt }).then(() =>
                    reload(),
                  )
                }
              >
                {t("add_version")}
              </Button>
              <ul className="space-y-2 text-sm">
                {selected.versions.map((version) => (
                  <li key={version.id} className="flex items-center justify-between gap-2">
                    <span>
                      v{version.version_number} · {version.status}
                    </span>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => void promoteTomatoPrompt(selected.id, version.id).then(() => reload())}
                    >
                      {t("promote")}
                    </Button>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
