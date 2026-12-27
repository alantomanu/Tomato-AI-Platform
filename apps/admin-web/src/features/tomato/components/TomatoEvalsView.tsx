"use client";

import { Button, EmptyState, Input, Spinner } from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useState } from "react";
import {
  createTomatoDataset,
  fetchTomatoEvalRun,
  fetchTomatoEvalRuns,
  fetchTomatoPrompts,
  fetchTomatoTeams,
  startTomatoEvalRun,
} from "@/features/tomato/services/tomatoService";
import type { TomatoEvalRun, TomatoPrompt, TomatoTeam } from "@/features/tomato/types/tomato";

export function TomatoEvalsView() {
  const t = useTranslations("tomato");
  const [teams, setTeams] = useState<TomatoTeam[]>([]);
  const [prompts, setPrompts] = useState<TomatoPrompt[]>([]);
  const [runs, setRuns] = useState<TomatoEvalRun[]>([]);
  const [datasetName, setDatasetName] = useState("refund-eval");
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setIsLoading(true);
    try {
      const [teamRows, promptRows, runRows] = await Promise.all([
        fetchTomatoTeams(),
        fetchTomatoPrompts(),
        fetchTomatoEvalRuns(),
      ]);
      setTeams(teamRows);
      setPrompts(promptRows);
      setRuns(runRows);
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

  return (
    <div className="space-y-6">
      {errorMessage ? (
        <p className="text-sm text-error" role="alert">
          {errorMessage}
        </p>
      ) : null}
      <label className="flex flex-col gap-1 text-sm">
        <span>{t("dataset_name")}</span>
        <Input value={datasetName} onChange={(event) => setDatasetName(event.target.value)} />
      </label>
      <Button
        type="button"
        onClick={() => {
          const team = teams[0];
          const versions = prompts.flatMap((prompt) => prompt.versions).slice(0, 2);
          if (!team || versions.length < 2) {
            setErrorMessage(t("empty_prompts"));
            return;
          }
          void (async () => {
            const dataset = await createTomatoDataset({
              team_id: team.id,
              name: datasetName,
              cases: [{ input: "Say refund approved", expected_output: { content: "refund" } }],
            });
            const run = await startTomatoEvalRun({
              team_id: team.id,
              dataset_id: dataset.id,
              name: `${datasetName}-run`,
              prompt_version_ids: versions.map((version) => version.id),
              model_names: ["gemini-3.5-flash-lite", "openai/gpt-oss-20b"],
            });
            for (let attempt = 0; attempt < 20; attempt += 1) {
              const current = await fetchTomatoEvalRun(run.id);
              if (current.status === "completed" || current.status === "failed") {
                break;
              }
              await new Promise((resolve) => setTimeout(resolve, 1000));
            }
            await reload();
          })();
        }}
      >
        {t("start_eval")}
      </Button>
      {runs.length === 0 ? (
        <EmptyState title={t("empty_evals")} description={t("evals_description")} />
      ) : (
        <ul className="space-y-2 text-sm">
          {runs.map((run) => (
            <li key={run.id} className="rounded-lg border border-outlineVariant px-3 py-2">
              {run.name} · {run.status}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
