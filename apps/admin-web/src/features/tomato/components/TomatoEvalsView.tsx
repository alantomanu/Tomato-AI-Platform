"use client";

import {
  Badge,
  Button,
  DataTable,
  DataTableBody,
  DataTableHead,
  DataTableRow,
  DataTableScroll,
  DataTableTd,
  DataTableTh,
  EmptyState,
  Input,
  ProgressBar,
  Select,
  Spinner,
} from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  createTomatoDataset,
  fetchTomatoEvalRun,
  fetchTomatoEvalRuns,
  fetchTomatoModels,
  fetchTomatoPrompts,
  fetchTomatoTeams,
  startTomatoEvalRun,
} from "@/features/tomato/services/tomatoService";
import type {
  TomatoEvalRun,
  TomatoEvalRunDetail,
  TomatoModel,
  TomatoPrompt,
  TomatoTeam,
} from "@/features/tomato/types/tomato";

const EVAL_POLL_INTERVAL_MS = 1000;
const EVAL_POLL_ATTEMPTS = 30;
const DEFAULT_MODEL_A = "gemini-3.5-flash-lite";
const DEFAULT_MODEL_B = "openai/gpt-oss-20b";

function chatModels(models: TomatoModel[]): TomatoModel[] {
  return models.filter((model) => model.is_embeddings_supported !== true);
}

function statusVariant(status: string): "neutral" | "info" | "success" | "warning" | "error" {
  if (status === "completed") {
    return "success";
  }
  if (status === "failed") {
    return "error";
  }
  if (status === "running") {
    return "info";
  }
  return "warning";
}

export function TomatoEvalsView() {
  const t = useTranslations("tomato");
  const [teams, setTeams] = useState<TomatoTeam[]>([]);
  const [prompts, setPrompts] = useState<TomatoPrompt[]>([]);
  const [models, setModels] = useState<TomatoModel[]>([]);
  const [runs, setRuns] = useState<TomatoEvalRun[]>([]);
  const [teamId, setTeamId] = useState("");
  const [datasetName, setDatasetName] = useState("refund-eval");
  const [versionA, setVersionA] = useState("");
  const [versionB, setVersionB] = useState("");
  const [modelA, setModelA] = useState(DEFAULT_MODEL_A);
  const [modelB, setModelB] = useState(DEFAULT_MODEL_B);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [selectedRun, setSelectedRun] = useState<TomatoEvalRunDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRunning, setIsRunning] = useState(false);
  const [progress, setProgress] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const cancelledRef = useRef(false);

  const versionOptions = useMemo(() => {
    return prompts
      .filter((prompt) => !teamId || prompt.team_id === teamId)
      .flatMap((prompt) =>
        prompt.versions.map((version) => ({
          id: version.id,
          label: `${prompt.name} · v${version.version_number} · ${version.status}`,
        })),
      );
  }, [prompts, teamId]);

  const teamRuns = useMemo(
    () => (teamId ? runs.filter((run) => run.team_id === teamId) : runs),
    [runs, teamId],
  );

  const availableModels = useMemo(() => chatModels(models), [models]);

  const modelNameById = useMemo(() => {
    return new Map(
      models.filter((model) => Boolean(model.id)).map((model) => [model.id as string, model.model_name]),
    );
  }, [models]);

  const versionLabelById = useMemo(() => {
    const labels = new Map<string, string>();
    for (const prompt of prompts) {
      for (const version of prompt.versions) {
        labels.set(version.id, `${prompt.name} · v${version.version_number}`);
      }
    }
    return labels;
  }, [prompts]);

  const applyTeam = (nextTeamId: string) => {
    setTeamId(nextTeamId);
    const ids = prompts
      .filter((prompt) => prompt.team_id === nextTeamId)
      .flatMap((prompt) => prompt.versions.map((version) => version.id));
    setVersionA(ids[0] ?? "");
    setVersionB(ids[1] ?? "");
    setSelectedRunId(runs.find((run) => run.team_id === nextTeamId)?.id ?? null);
  };

  const reload = useCallback(async (showSpinner = false) => {
    if (showSpinner) {
      setIsLoading(true);
    }
    try {
      const [teamRows, promptRows, runRows, modelRows] = await Promise.all([
        fetchTomatoTeams(),
        fetchTomatoPrompts(),
        fetchTomatoEvalRuns(),
        fetchTomatoModels(),
      ]);
      setTeams(teamRows);
      setPrompts(promptRows);
      setRuns(runRows);
      setModels(modelRows);
      const preferredTeamId =
        teamRows.find((team) => {
          const count = promptRows
            .filter((prompt) => prompt.team_id === team.id)
            .reduce((sum, prompt) => sum + prompt.versions.length, 0);
          return count >= 2;
        })?.id ||
        teamRows[0]?.id ||
        "";
      setTeamId((current) =>
        current && teamRows.some((team) => team.id === current) ? current : preferredTeamId,
      );
      const chats = chatModels(modelRows);
      if (chats[0]?.model_name) {
        setModelA((current) => current || chats[0]?.model_name || DEFAULT_MODEL_A);
      }
      if (chats[1]?.model_name) {
        setModelB((current) => current || chats[1]?.model_name || DEFAULT_MODEL_B);
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("load_error"));
    } finally {
      setIsLoading(false);
    }
  }, [t]);

  useEffect(() => {
    cancelledRef.current = false;
    void reload(true);
    return () => {
      cancelledRef.current = true;
    };
  }, [reload]);

  useEffect(() => {
    const ids = versionOptions.map((option) => option.id);
    setVersionA((current) => (ids.includes(current) ? current : ids[0] ?? ""));
    setVersionB((current) => {
      if (ids.includes(current) && current !== versionA) {
        return current;
      }
      return ids.find((id) => id !== (ids.includes(versionA) ? versionA : ids[0])) ?? "";
    });
  }, [versionA, versionOptions]);

  useEffect(() => {
    if (teamRuns.length === 0) {
      setSelectedRunId(null);
      return;
    }
    if (!selectedRunId || !teamRuns.some((run) => run.id === selectedRunId)) {
      setSelectedRunId(teamRuns[0]?.id ?? null);
    }
  }, [selectedRunId, teamRuns]);

  useEffect(() => {
    if (!selectedRunId) {
      setSelectedRun(null);
      return;
    }
    let cancelled = false;
    void fetchTomatoEvalRun(selectedRunId)
      .then((detail) => {
        if (!cancelled) {
          setSelectedRun(detail);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setErrorMessage(error instanceof Error ? error.message : t("load_error"));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedRunId, t]);

  const statusLabel = (status: string) => {
    if (status === "queued") {
      return t("status_queued");
    }
    if (status === "running") {
      return t("status_running");
    }
    if (status === "completed") {
      return t("status_completed");
    }
    if (status === "failed") {
      return t("status_failed");
    }
    return status;
  };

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

      <form
        className="grid shrink-0 grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (!teamId) {
            setErrorMessage(t("select_team"));
            return;
          }
          if (!versionA || !versionB || versionA === versionB) {
            setErrorMessage(t("eval_need_versions"));
            return;
          }
          if (!modelA || !modelB) {
            setErrorMessage(t("eval_need_models"));
            return;
          }
          setIsRunning(true);
          setProgress(8);
          setErrorMessage(null);
          void (async () => {
            try {
              const dataset = await createTomatoDataset({
                team_id: teamId,
                name: datasetName,
                cases: [{ input: "Say refund approved", expected_output: { content: "refund" } }],
              });
              const run = await startTomatoEvalRun({
                team_id: teamId,
                dataset_id: dataset.id,
                name: `${datasetName}-run`,
                prompt_version_ids: [versionA, versionB],
                model_names: [modelA, modelB],
              });
              setSelectedRunId(run.id);
              for (let attempt = 0; attempt < EVAL_POLL_ATTEMPTS; attempt += 1) {
                if (cancelledRef.current) {
                  return;
                }
                const current = await fetchTomatoEvalRun(run.id);
                if (cancelledRef.current) {
                  return;
                }
                setSelectedRun(current);
                setProgress(Math.min(96, 12 + attempt * 3));
                if (current.status === "completed" || current.status === "failed") {
                  break;
                }
                await new Promise((resolve) => setTimeout(resolve, EVAL_POLL_INTERVAL_MS));
              }
              setProgress(100);
              await reload();
            } catch (error) {
              setErrorMessage(error instanceof Error ? error.message : t("load_error"));
            } finally {
              setIsRunning(false);
            }
          })();
        }}
      >
        <Select label={t("eval_team")} value={teamId} onChange={(event) => applyTeam(event.target.value)}>
          {teams.map((team) => (
            <option key={team.id} value={team.id}>
              {team.name} · {team.slug}
            </option>
          ))}
        </Select>
        <label className="flex flex-col gap-1 text-sm">
          <span>{t("dataset_name")}</span>
          <Input value={datasetName} onChange={(event) => setDatasetName(event.target.value)} />
        </label>
        <Select
          label={t("prompt_version_a")}
          value={versionA}
          onChange={(event) => setVersionA(event.target.value)}
        >
          <option value="">{t("prompt_version_a")}</option>
          {versionOptions.map((option) => (
            <option key={option.id} value={option.id}>
              {option.label}
            </option>
          ))}
        </Select>
        <Select
          label={t("prompt_version_b")}
          value={versionB}
          onChange={(event) => setVersionB(event.target.value)}
        >
          <option value="">{t("prompt_version_b")}</option>
          {versionOptions.map((option) => (
            <option key={`b-${option.id}`} value={option.id}>
              {option.label}
            </option>
          ))}
        </Select>
        <Select label={t("model_a")} value={modelA} onChange={(event) => setModelA(event.target.value)}>
          {(availableModels.length > 0 ? availableModels : [{ model_name: DEFAULT_MODEL_A }]).map(
            (model) => (
              <option key={model.model_name} value={model.model_name}>
                {model.model_name}
              </option>
            ),
          )}
        </Select>
        <Select label={t("model_b")} value={modelB} onChange={(event) => setModelB(event.target.value)}>
          {(availableModels.length > 0 ? availableModels : [{ model_name: DEFAULT_MODEL_B }]).map(
            (model) => (
              <option key={`b-${model.model_name}`} value={model.model_name}>
                {model.model_name}
              </option>
            ),
          )}
        </Select>
        <div className="sm:col-span-2 lg:col-span-3">
          {versionOptions.length < 2 ? (
            <p className="mb-2 text-sm text-onSurfaceVariant">{t("eval_team_needs_versions")}</p>
          ) : null}
          <Button
            type="submit"
            className="w-full sm:w-auto"
            disabled={isRunning || versionOptions.length < 2}
          >
            {isRunning ? t("eval_running") : t("start_eval")}
          </Button>
        </div>
      </form>

      {isRunning ? (
        <div className="shrink-0 space-y-2">
          <p className="text-sm text-onSurfaceVariant">{t("eval_running")}</p>
          <ProgressBar value={progress} aria-label={t("eval_running")} shimmer />
        </div>
      ) : null}

      {teamRuns.length === 0 ? (
        <EmptyState title={t("empty_evals")} description={t("evals_description")} />
      ) : (
        <div className="grid min-h-0 flex-1 grid-cols-1 grid-rows-[auto_minmax(12rem,1fr)] gap-4 lg:grid-cols-[minmax(0,18rem)_minmax(0,1fr)] lg:grid-rows-1">
          <ul
            aria-label={t("eval_runs")}
            className="h-48 min-h-0 space-y-2 overflow-y-auto overflow-x-hidden lg:h-auto lg:min-h-0"
          >
            {teamRuns.map((run) => (
              <li key={run.id}>
                <button
                  type="button"
                  onClick={() => setSelectedRunId(run.id)}
                  className={`min-h-12 w-full rounded-lg border px-3 py-2 text-left text-sm ${
                    selectedRunId === run.id
                      ? "border-primary-600 bg-primary-50"
                      : "border-outlineVariant bg-surfaceLow"
                  }`}
                >
                  <span className="block font-medium text-onSurface">{run.name}</span>
                  <span className="mt-1 inline-flex">
                    <Badge variant={statusVariant(run.status)}>{statusLabel(run.status)}</Badge>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <section className="flex min-h-0 flex-col gap-2 overflow-hidden">
            <h2 className="shrink-0 text-sm font-semibold text-onSurface">{t("eval_comparison")}</h2>
            {!selectedRun ? (
              <p className="text-sm text-onSurfaceVariant">{t("select_run")}</p>
            ) : !selectedRun.comparison || selectedRun.comparison.length === 0 ? (
              <p className="text-sm text-onSurfaceVariant">{t("no_comparison")}</p>
            ) : (
              <DataTableScroll>
                <DataTable>
                  <DataTableHead>
                    <tr>
                      <DataTableTh>{t("prompt_version")}</DataTableTh>
                      <DataTableTh>{t("model")}</DataTableTh>
                      <DataTableTh>{t("accuracy")}</DataTableTh>
                      <DataTableTh>{t("avg_latency")}</DataTableTh>
                      <DataTableTh>{t("avg_cost")}</DataTableTh>
                      <DataTableTh>{t("cases")}</DataTableTh>
                    </tr>
                  </DataTableHead>
                  <DataTableBody>
                    {selectedRun.comparison.map((row) => (
                      <DataTableRow key={`${row.prompt_version_id ?? "none"}-${row.model_id}`}>
                        <DataTableTd>
                          {row.prompt_version_id
                            ? (versionLabelById.get(row.prompt_version_id) ?? row.prompt_version_id)
                            : "—"}
                        </DataTableTd>
                        <DataTableTd>{modelNameById.get(row.model_id) ?? row.model_id}</DataTableTd>
                        <DataTableTd>{row.accuracy.toFixed(2)}</DataTableTd>
                        <DataTableTd>{Math.round(row.avg_latency_ms)}</DataTableTd>
                        <DataTableTd>{row.avg_cost.toFixed(6)}</DataTableTd>
                        <DataTableTd>{row.cases}</DataTableTd>
                      </DataTableRow>
                    ))}
                  </DataTableBody>
                </DataTable>
              </DataTableScroll>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
