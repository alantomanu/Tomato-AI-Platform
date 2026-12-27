"use client";

import { Button, ConfirmDialog, EmptyState, Input, Select, Spinner } from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import type { useTomatoTeamsController } from "@/features/tomato/hooks/useTomatoTeamsController";

type Controller = ReturnType<typeof useTomatoTeamsController>;

export function TomatoTeamsView({ controller }: { controller: Controller }) {
  const t = useTranslations("tomato");
  const [query, setQuery] = useState("");

  const filteredTeams = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) {
      return controller.teams;
    }
    return controller.teams.filter((team) => {
      const hay = `${team.name} ${team.slug} ${team.status}`.toLowerCase();
      return hay.includes(needle);
    });
  }, [controller.teams, query]);

  if (controller.isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-onSurfaceVariant">
        <Spinner />
        {t("loading")}
      </div>
    );
  }

  const selectedTeam = controller.teams.find((row) => row.id === controller.selectedTeamId) ?? null;

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      {controller.errorMessage ? (
        <p className="rounded-lg border border-error/40 bg-error/10 px-3 py-2 text-sm text-error" role="alert">
          {controller.errorMessage}
        </p>
      ) : null}

      <form
        className="flex shrink-0 flex-col gap-3 sm:flex-row sm:items-end"
        onSubmit={(event) => {
          event.preventDefault();
          void controller.createTeam();
        }}
      >
        <label className="flex min-w-0 flex-1 flex-col gap-1 text-sm">
          <span>{t("team_name")}</span>
          <Input
            value={controller.teamName}
            onChange={(event) => controller.setTeamName(event.target.value)}
            placeholder={t("team_name_placeholder")}
          />
        </label>
        <Button type="submit" className="w-full sm:w-auto" disabled={controller.isMutating}>
          {t("create_team")}
        </Button>
      </form>

      {controller.teams.length === 0 ? (
        <EmptyState title={t("empty_teams")} description={t("teams_description")} />
      ) : (
        <div className="grid min-h-0 flex-1 grid-cols-1 grid-rows-[auto_minmax(12rem,1fr)] gap-4 lg:grid-cols-[minmax(0,18rem)_minmax(0,1fr)] lg:grid-rows-1">
          <section className="flex min-h-0 flex-col gap-2">
            <label className="flex shrink-0 flex-col gap-1 text-sm">
              <span>{t("search_teams")}</span>
              <Input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={t("search_teams_placeholder")}
              />
            </label>
            <ul
              aria-label={t("team_list")}
              className="h-48 min-h-0 space-y-2 overflow-y-auto overflow-x-hidden lg:h-auto lg:flex-1"
            >
              {filteredTeams.length === 0 ? (
                <li className="px-1 text-sm text-onSurfaceVariant">{t("no_matching_teams")}</li>
              ) : (
                filteredTeams.map((team) => (
                  <li key={team.id}>
                    <button
                      type="button"
                      onClick={() => controller.setSelectedTeamId(team.id)}
                      className={`min-h-12 w-full rounded-lg border px-3 py-2 text-left text-sm ${
                        controller.selectedTeamId === team.id
                          ? "border-primary-600 bg-primary-50"
                          : "border-outlineVariant bg-surfaceLow"
                      }`}
                    >
                      <span className="block font-medium text-onSurface">{team.name}</span>
                      <span className="block text-onSurfaceVariant">
                        {team.slug} · {team.status}
                      </span>
                    </button>
                  </li>
                ))
              )}
            </ul>
          </section>

          <section
            aria-label={t("team_details")}
            className="min-h-0 space-y-4 overflow-y-auto overflow-x-hidden rounded-xl border border-outlineVariant bg-surfaceLow p-4"
          >
            <div className="flex flex-wrap gap-2">
              <Button type="button" onClick={() => void controller.issueKey()} disabled={controller.isMutating}>
                {t("create_key")}
              </Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  if (selectedTeam) {
                    void controller.setTeamStatus(
                      selectedTeam.id,
                      selectedTeam.status === "active" ? "disabled" : "active",
                    );
                  }
                }}
              >
                {selectedTeam?.status === "active" ? t("deactivate") : t("activate")}
              </Button>
            </div>

            {controller.revealedKey ? (
              <div className="rounded-lg border border-primary-300 bg-primary-50 p-3 text-sm">
                <p className="font-semibold">{t("key_once_title")}</p>
                <p className="mt-1 text-onSurfaceVariant">{t("key_once_body")}</p>
                <code className="mt-2 block break-all">{controller.revealedKey}</code>
              </div>
            ) : null}

            <div>
              <h3 className="text-sm font-semibold">{t("keys")}</h3>
              <ul className="mt-2 space-y-2">
                {controller.keys.map((key) => (
                  <li
                    key={key.id}
                    className="flex flex-col gap-2 rounded-lg border border-outlineVariant px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <span className="text-sm">
                      {key.name} · {key.key_prefix} · {key.status}
                    </span>
                    {key.status === "active" ? (
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => controller.setRevokeTarget(key)}
                      >
                        {t("revoke_key")}
                      </Button>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1 text-sm">
                <span>{t("routing")}</span>
                <Select
                  value={controller.strategy}
                  onChange={(event) => controller.setStrategy(event.target.value)}
                >
                  <option value="cheapest">{t("strategy_cheapest")}</option>
                  <option value="fastest">{t("strategy_fastest")}</option>
                  <option value="best_quality">{t("strategy_best_quality")}</option>
                </Select>
              </label>
              <div className="flex items-end">
                <Button type="button" className="w-full sm:w-auto" onClick={() => void controller.saveRouting()}>
                  {t("save_routing")}
                </Button>
              </div>
              <label className="flex flex-col gap-1 text-sm">
                <span>{t("rpm")}</span>
                <Input value={controller.rpm} onChange={(event) => controller.setRpm(event.target.value)} />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                <span>{t("budget_inr")}</span>
                <Input
                  value={controller.budgetInr}
                  onChange={(event) => controller.setBudgetInr(event.target.value)}
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                <span>{t("token_limit")}</span>
                <Input
                  value={controller.tokenLimit}
                  onChange={(event) => controller.setTokenLimit(event.target.value)}
                />
              </label>
              <Button type="button" className="w-full sm:w-auto" onClick={() => void controller.saveLimits()}>
                {t("save_limits")}
              </Button>
              <label className="flex flex-col gap-1 text-sm sm:col-span-2">
                <span>{t("blocked_topics")}</span>
                <Input
                  value={controller.blockedTopics}
                  onChange={(event) => controller.setBlockedTopics(event.target.value)}
                  placeholder={t("blocked_topics_placeholder")}
                />
              </label>
              <Button type="button" className="w-full sm:w-auto" onClick={() => void controller.saveGuardrails()}>
                {t("save_guardrails")}
              </Button>
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={controller.revokeTarget !== null}
        title={t("revoke_title")}
        description={t("revoke_body")}
        confirmLabel={t("revoke_key")}
        variant="danger"
        pending={controller.isMutating}
        onConfirm={() => void controller.confirmRevoke()}
        onClose={() => controller.setRevokeTarget(null)}
      />
    </div>
  );
}
