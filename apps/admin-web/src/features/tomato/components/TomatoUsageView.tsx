"use client";

import { EmptyState, Spinner } from "@fsdp/ui";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { fetchTomatoUsage } from "@/features/tomato/services/tomatoService";
import type { TomatoUsageRow } from "@/features/tomato/types/tomato";

export function TomatoUsageView() {
  const t = useTranslations("tomato");
  const [rows, setRows] = useState<TomatoUsageRow[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const usage = await fetchTomatoUsage();
        if (!cancelled) {
          setRows(usage);
        }
      } catch (error) {
        if (!cancelled) {
          setErrorMessage(error instanceof Error ? error.message : t("load_error"));
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [t]);

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-onSurfaceVariant">
        <Spinner />
        {t("loading")}
      </div>
    );
  }
  if (errorMessage) {
    return (
      <p className="text-sm text-error" role="alert">
        {errorMessage}
      </p>
    );
  }
  if (rows.length === 0) {
    return <EmptyState title={t("empty_usage")} description={t("usage_description")} />;
  }
  return (
    <div className="overflow-x-auto rounded-xl border border-outlineVariant">
      <table className="min-w-full text-left text-sm">
        <thead className="bg-surfaceLow text-onSurfaceVariant">
          <tr>
            <th className="px-3 py-2">{t("tokens")}</th>
            <th className="px-3 py-2">{t("spend")}</th>
            <th className="px-3 py-2">{t("usage_source")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} className="border-t border-outlineVariant">
              <td className="px-3 py-2">{row.total_tokens}</td>
              <td className="px-3 py-2">{row.total_cost_inr}</td>
              <td className="px-3 py-2">{row.usage_source}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
