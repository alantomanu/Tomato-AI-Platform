"use client";

import { useCallback, useEffect, useState } from "react";
import type {
  ApiApplicationRow,
  RegisterApplicationResult,
} from "@/features/api-applications/types/apiApplications";
import {
  deleteApiApplication,
  fetchApiApplications,
  patchApiApplicationStatus,
  registerApiApplication,
} from "@/features/api-applications/services/apiApplicationsService";

export interface ApiApplicationsController {
  applications: ApiApplicationRow[];
  isLoading: boolean;
  isMutating: boolean;
  errorMessage: string | null;
  clearError: () => void;
  flashMessage: string | null;
  dismissFlash: () => void;
  reload: () => Promise<void>;
  registerApp: (displayName: string) => Promise<RegisterApplicationResult | null>;
  setStatus: (
    applicationId: string,
    status: "active" | "inactive",
  ) => Promise<void>;
  deleteApplication: (applicationId: string) => Promise<void>;
}

export function useApiApplicationsController(): ApiApplicationsController {
  const [applications, setApplications] = useState<ApiApplicationRow[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isMutating, setIsMutating] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [flashMessage, setFlashMessage] = useState<string | null>(null);

  const clearError = useCallback(() => setErrorMessage(null), []);
  const dismissFlash = useCallback(() => setFlashMessage(null), []);

  const reload = useCallback(async () => {
    setErrorMessage(null);
    setIsLoading(true);
    try {
      const rows = await fetchApiApplications();
      setApplications(rows);
    } catch (e) {
      setErrorMessage(e instanceof Error ? e.message : "Request failed");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const registerApp = useCallback(
    async (displayName: string): Promise<RegisterApplicationResult | null> => {
      setIsMutating(true);
      setErrorMessage(null);
      try {
        const created = await registerApiApplication({ displayName });
        setFlashMessage(
          "Application registered. Copy and store the client secret now; it cannot be shown again after you dismiss the banner.",
        );
        await reload();
        return created;
      } catch (e) {
        setErrorMessage(e instanceof Error ? e.message : "Request failed");
        return null;
      } finally {
        setIsMutating(false);
      }
    },
    [reload],
  );

  const deleteApplication = useCallback(
    async (applicationId: string): Promise<void> => {
      setIsMutating(true);
      setErrorMessage(null);
      try {
        await deleteApiApplication(applicationId);
        setFlashMessage("Application deleted.");
        await reload();
      } catch (e) {
        setErrorMessage(e instanceof Error ? e.message : "Request failed");
      } finally {
        setIsMutating(false);
      }
    },
    [reload],
  );

  const setStatus = useCallback(
    async (applicationId: string, status: "active" | "inactive") => {
      setIsMutating(true);
      setErrorMessage(null);
      try {
        await patchApiApplicationStatus({ applicationId, status });
        setFlashMessage(
          status === "active" ? "Application activated." : "Application deactivated.",
        );
        await reload();
      } catch (e) {
        setErrorMessage(e instanceof Error ? e.message : "Request failed");
      } finally {
        setIsMutating(false);
      }
    },
    [reload],
  );

  return {
    applications,
    isLoading,
    isMutating,
    errorMessage,
    clearError,
    flashMessage,
    dismissFlash,
    reload,
    registerApp,
    setStatus,
    deleteApplication,
  };
}
