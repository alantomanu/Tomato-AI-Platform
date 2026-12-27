"use client";

import { useId, useState } from "react";
import {
  Alert,
  Badge,
  ConfirmDialog,
  IconTooltipWrap,
  Spinner,
  TextField,
  useToast,
} from "@fsdp/ui";
import {
  CheckCircleIcon,
  ClipboardIcon,
  CloseIcon,
  DocumentDuplicateIcon,
  EyeIcon,
  EyeSlashIcon,
  PauseIcon,
  PlayIcon,
  PlusIcon,
  TrashIcon,
} from "@/components/layout/icons";
import type { ApiApplicationsController } from "@/features/api-applications/hooks/useApiApplicationsController";
import { useTranslations } from "next-intl";

/* `!text-*` overrides Tailwind preflight `button { color: inherit }` so SVG `stroke="currentColor"` is visible. */
const ACTION_ICON =
  "inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-outline bg-surfaceLow !text-primary-700 shadow-sm transition-colors hover:bg-surfaceContainer hover:!text-primary-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2 cursor-pointer disabled:cursor-not-allowed disabled:opacity-60";

const ACTION_ICON_PRIMARY =
  "inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary-600 !text-white shadow-sm transition-colors hover:bg-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2 cursor-pointer disabled:cursor-not-allowed disabled:opacity-60";

const ACTION_ICON_DANGER =
  "inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-error/40 bg-surfaceLow !text-error shadow-sm transition-colors hover:bg-error/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-error focus-visible:ring-offset-2 cursor-pointer disabled:cursor-not-allowed disabled:opacity-60";

function formatDate(iso: string | null | undefined): string {
  if (!iso) {
    return "—";
  }
  try {
    return new Intl.DateTimeFormat(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function ApiApplicationsView({
  controller,
}: {
  readonly controller: ApiApplicationsController;
}) {
  const t = useTranslations("api_applications");
  const tCommon = useTranslations("common");
  const toast = useToast();
  const baseId = useId();
  const tid = (suffix: string) => `${baseId}-${suffix}`;

  const [registerOpen, setRegisterOpen] = useState(false);
  const [displayName, setDisplayName] = useState("");
  const [lastRegisteredSecret, setLastRegisteredSecret] = useState<{
    clientId: string;
    secret: string;
  } | null>(null);
  const [revealClientSecret, setRevealClientSecret] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<{
    id: string;
    displayName: string;
    clientId: string;
  } | null>(null);
  const [deleteSubmitting, setDeleteSubmitting] = useState(false);

  return (
    <div className="space-y-8">
      <ConfirmDialog
        open={deleteTarget !== null}
        title={t("delete_application_confirm_title")}
        description={
          deleteTarget ? (
            <div className="space-y-2">
              <p>{t("delete_application_confirm_body")}</p>
              <p>
                <span className="font-medium text-onSurface">{deleteTarget.displayName}</span>
              </p>
              <p className="font-mono text-xs text-onSurface break-all">{deleteTarget.clientId}</p>
            </div>
          ) : null
        }
        variant="danger"
        confirmLabel={t("delete_application")}
        confirmVariant="danger"
        isSubmitting={deleteSubmitting}
        closeOnSuccessfulConfirm
        submittingLabel={tCommon("deleting")}
        onClose={() => {
          if (!deleteSubmitting) {
            setDeleteTarget(null);
          }
        }}
        onConfirm={async () => {
          if (!deleteTarget) {
            return;
          }
          setDeleteSubmitting(true);
          try {
            await controller.deleteApplication(deleteTarget.id);
          } finally {
            setDeleteSubmitting(false);
          }
        }}
      />
      {controller.flashMessage ? (
        <Alert variant="success" title={tCommon("done")} onDismiss={controller.dismissFlash}>
          {controller.flashMessage}
        </Alert>
      ) : null}
      {controller.errorMessage ? (
        <Alert variant="error" title={tCommon("error")} onDismiss={controller.clearError}>
          {controller.errorMessage}
        </Alert>
      ) : null}
      {lastRegisteredSecret ? (
        <Alert
          variant="warning"
          title={t("secret_once_title")}
          onDismiss={() => {
            setLastRegisteredSecret(null);
            setRevealClientSecret(false);
          }}
        >
          <p className="mb-3 text-sm text-onSurfaceVariant">{t("secret_masked_hint")}</p>
          <div className="space-y-3 text-sm">
            <div>
              <span className="font-medium text-onSurface">Client id</span>
              <div className="mt-1 flex flex-wrap items-center gap-2">
                <code className="max-w-full break-all rounded bg-surfaceContainer px-2 py-1 font-mono text-xs text-onSurface">
                  {lastRegisteredSecret.clientId}
                </code>
                <IconTooltipWrap
                  tooltipId={tid("copy-reg-client-id")}
                  heading={t("tooltips.copy_client_id.heading")}
                  description={t("tooltips.copy_client_id.description")}
                >
                  <button
                    type="button"
                    className={ACTION_ICON}
                    aria-label={t("tooltips.copy_client_id.heading")}
                    aria-describedby={tid("copy-reg-client-id")}
                    onClick={async () => {
                      try {
                        await navigator.clipboard.writeText(lastRegisteredSecret.clientId);
                        toast.showToast("Client id copied", "success");
                      } catch {
                        toast.showToast("Could not copy", "error");
                      }
                    }}
                  >
                    <DocumentDuplicateIcon className="h-4 w-4" />
                  </button>
                </IconTooltipWrap>
              </div>
            </div>
            <div>
              <span className="font-medium text-onSurface">Client secret</span>
              <div className="mt-1 flex flex-col gap-2 sm:flex-row sm:items-stretch">
                <input
                  readOnly
                  type={revealClientSecret ? "text" : "password"}
                  autoComplete="new-password"
                  spellCheck={false}
                  value={lastRegisteredSecret.secret}
                  className="min-w-0 flex-1 rounded border border-outline bg-surface px-2 py-2 font-mono text-xs text-onSurface"
                  aria-label={tCommon("client_secret")}
                />
                <div className="flex flex-wrap gap-2">
                  <IconTooltipWrap
                    tooltipId={tid("toggle-secret")}
                    heading={
                      revealClientSecret
                        ? t("tooltips.hide_secret.heading")
                        : t("tooltips.show_secret.heading")
                    }
                    description={
                      revealClientSecret
                        ? t("tooltips.hide_secret.description")
                        : t("tooltips.show_secret.description")
                    }
                  >
                    <button
                      type="button"
                      className={ACTION_ICON}
                      aria-label={
                        revealClientSecret
                          ? t("tooltips.hide_secret.heading")
                          : t("tooltips.show_secret.heading")
                      }
                      aria-describedby={tid("toggle-secret")}
                      onClick={() => setRevealClientSecret((v) => !v)}
                    >
                      {revealClientSecret ? (
                        <EyeSlashIcon className="h-4 w-4" />
                      ) : (
                        <EyeIcon className="h-4 w-4" />
                      )}
                    </button>
                  </IconTooltipWrap>
                  <IconTooltipWrap
                    tooltipId={tid("copy-reg-secret")}
                    heading={t("tooltips.copy_secret.heading")}
                    description={t("tooltips.copy_secret.description")}
                  >
                    <button
                      type="button"
                      className={ACTION_ICON}
                      aria-label={t("tooltips.copy_secret.heading")}
                      aria-describedby={tid("copy-reg-secret")}
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(lastRegisteredSecret.secret);
                          toast.showToast("Client secret copied", "success");
                        } catch {
                          toast.showToast("Could not copy", "error");
                        }
                      }}
                    >
                      <ClipboardIcon className="h-4 w-4" />
                    </button>
                  </IconTooltipWrap>
                </div>
              </div>
            </div>
          </div>
          <IconTooltipWrap
            tooltipId={tid("copy-env-block")}
            heading={t("tooltips.copy_env_block.heading")}
            description={t("tooltips.copy_env_block.description")}
            className="mt-4"
          >
            <button
              type="button"
              className={ACTION_ICON}
              aria-label={t("tooltips.copy_env_block.heading")}
              aria-describedby={tid("copy-env-block")}
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(
                    `client_id=${lastRegisteredSecret.clientId}\nclient_secret=${lastRegisteredSecret.secret}`,
                  );
                  toast.showToast("Copied client id and secret", "success");
                } catch {
                  toast.showToast("Could not copy", "error");
                }
              }}
            >
              <ClipboardIcon className="h-4 w-4" />
            </button>
          </IconTooltipWrap>
        </Alert>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div />
        <IconTooltipWrap
          tooltipId={tid("register-new")}
          heading={t("tooltips.register_new.heading")}
          description={t("tooltips.register_new.description")}
        >
          <button
            type="button"
            className={ACTION_ICON_PRIMARY}
            aria-label={t("tooltips.register_new.heading")}
            aria-describedby={tid("register-new")}
            onClick={() => {
              setRegisterOpen(true);
              setDisplayName("");
            }}
          >
            <PlusIcon className="h-4 w-4 shrink-0" />
          </button>
        </IconTooltipWrap>
      </div>

      {registerOpen ? (
        <div className="rounded-xl border border-outlineVariant bg-surfaceLow p-6 shadow-sm">
          <h3 className="text-lg font-semibold text-onSurface">
            {t("register_title")}
          </h3>
          <form
            className="mt-4 space-y-4"
            onSubmit={async (e) => {
              e.preventDefault();
              const created = await controller.registerApp(displayName);
              if (created) {
                setRevealClientSecret(false);
                setLastRegisteredSecret({
                  clientId: created.client_id,
                  secret: created.client_secret,
                });
                setRegisterOpen(false);
              }
            }}
          >
            <TextField
              label={t("display_name_label")}
              value={displayName}
              onChange={(ev) => setDisplayName(ev.target.value)}
              required
              disabled={controller.isMutating}
            />
            <div className="flex flex-wrap gap-2">
              <IconTooltipWrap
                tooltipId={tid("submit-register")}
                heading={t("tooltips.submit_register.heading")}
                description={t("tooltips.submit_register.description")}
              >
                <button
                  type="submit"
                  className={ACTION_ICON_PRIMARY}
                  disabled={controller.isMutating}
                  aria-label={t("tooltips.submit_register.heading")}
                  aria-describedby={tid("submit-register")}
                >
                  {controller.isMutating ? (
                    <span
                      className="inline-block h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent opacity-80"
                      aria-hidden
                    />
                  ) : (
                    <CheckCircleIcon className="h-4 w-4" />
                  )}
                </button>
              </IconTooltipWrap>
              <IconTooltipWrap
                tooltipId={tid("cancel-register")}
                heading={t("tooltips.cancel_register.heading")}
                description={t("tooltips.cancel_register.description")}
              >
                <button
                  type="button"
                  className={ACTION_ICON}
                  disabled={controller.isMutating}
                  aria-label={t("tooltips.cancel_register.heading")}
                  aria-describedby={tid("cancel-register")}
                  onClick={() => setRegisterOpen(false)}
                >
                  <CloseIcon className="h-4 w-4" />
                </button>
              </IconTooltipWrap>
            </div>
          </form>
        </div>
      ) : null}

      {controller.isLoading ? (
        <div className="flex justify-center py-16">
          <Spinner />
        </div>
      ) : controller.applications.length === 0 ? (
        <p className="text-center text-sm text-onSurfaceVariant">
          {t("empty_state")}
        </p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-outlineVariant">
              <table className="min-w-full divide-y divide-outline text-left text-sm">
                <thead className="bg-surfaceContainer text-onSurfaceVariant">
                  <tr>
                    <th className="px-4 py-3 font-medium">Name</th>
                    <th className="px-4 py-3 font-medium">Client id</th>
                    <th className="px-4 py-3 font-medium">Scopes</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                    <th className="px-4 py-3 font-medium">Created</th>
                    <th className="px-4 py-3 font-medium text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline bg-surface">
                  {controller.applications.map((app) => (
                    <tr key={app.id}>
                      <td className="px-4 py-3 font-medium text-onSurface">
                        {app.display_name}
                      </td>
                      <td className="max-w-[220px] px-4 py-3">
                        <code className="break-all text-xs text-onSurfaceVariant">
                          {app.client_id}
                        </code>
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1">
                          {app.allowed_scopes.map((s) => (
                            <Badge key={s} variant="neutral">
                              {s}
                            </Badge>
                          ))}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant={app.status === "active" ? "success" : "neutral"}>
                          {app.status}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-onSurfaceVariant">
                        {formatDate(app.created_at)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="flex flex-wrap justify-end gap-2">
                          {app.status === "active" ? (
                            <IconTooltipWrap
                              tooltipId={tid(`deactivate-${app.id}`)}
                              heading={t("tooltips.deactivate.heading")}
                              description={t("tooltips.deactivate.description")}
                            >
                              <button
                                type="button"
                                className={ACTION_ICON}
                                disabled={controller.isMutating}
                                aria-label={t("tooltips.deactivate.heading")}
                                aria-describedby={tid(`deactivate-${app.id}`)}
                                onClick={() => void controller.setStatus(app.id, "inactive")}
                              >
                                <PauseIcon className="h-4 w-4" />
                              </button>
                            </IconTooltipWrap>
                          ) : (
                            <IconTooltipWrap
                              tooltipId={tid(`activate-${app.id}`)}
                              heading={t("tooltips.activate.heading")}
                              description={t("tooltips.activate.description")}
                            >
                              <button
                                type="button"
                                className={ACTION_ICON}
                                disabled={controller.isMutating}
                                aria-label={t("tooltips.activate.heading")}
                                aria-describedby={tid(`activate-${app.id}`)}
                                onClick={() => void controller.setStatus(app.id, "active")}
                              >
                                <PlayIcon className="h-4 w-4" />
                              </button>
                            </IconTooltipWrap>
                          )}
                          <IconTooltipWrap
                            tooltipId={tid(`delete-${app.id}`)}
                            heading={t("tooltips.delete_application.heading")}
                            description={t("tooltips.delete_application.description")}
                          >
                            <button
                              type="button"
                              className={ACTION_ICON_DANGER}
                              disabled={controller.isMutating}
                              aria-label={t("tooltips.delete_application.heading")}
                              aria-describedby={tid(`delete-${app.id}`)}
                              onClick={() =>
                                setDeleteTarget({
                                  id: app.id,
                                  displayName: app.display_name,
                                  clientId: app.client_id,
                                })
                              }
                            >
                              <TrashIcon className="h-4 w-4" />
                            </button>
                          </IconTooltipWrap>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
        </div>
      )}
    </div>
  );
}
