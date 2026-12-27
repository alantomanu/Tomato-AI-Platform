"use client";

import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import { useEffect, useId, useRef } from "react";
import { cn } from "./lib/cn";
import { Button } from "./Button";
import { IconTooltipWrap } from "./IconTooltipWrap";
import { CloseIcon } from "./icons/CloseIcon";

export type ConfirmDialogVariant = "default" | "danger";

export interface ConfirmDialogProps {
  readonly open: boolean;
  readonly title: string;
  readonly description?: ReactNode;
  readonly message?: string;
  readonly confirmLabel?: string;
  readonly cancelLabel?: string;
  readonly variant?: ConfirmDialogVariant;
  readonly confirmVariant?: "primary" | "danger";
  readonly pending?: boolean;
  readonly isSubmitting?: boolean;
  readonly confirmDisabled?: boolean;
  readonly onConfirm: () => void | Promise<void>;
  readonly onClose: () => void;
  /**
   * When true, await `onConfirm` and call `onClose` only after it resolves (async confirm flows).
   * When false (default), fire `onConfirm` without blocking close — parent controls dialog state.
   */
  readonly closeOnSuccessfulConfirm?: boolean;
  /** Button label while `isSubmitting` is true */
  readonly submittingLabel?: string;
}

function isDanger(
  variant: ConfirmDialogVariant | undefined,
  confirmVariant: "primary" | "danger" | undefined,
): boolean {
  if (confirmVariant === "danger") {
    return true;
  }
  return variant === "danger";
}

/** Modal confirmation — replaces browser `confirm` / `alert` (rule 16). */
export function ConfirmDialog({
  open,
  title,
  description,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  variant = "default",
  confirmVariant,
  pending = false,
  isSubmitting = false,
  confirmDisabled = false,
  closeOnSuccessfulConfirm = false,
  submittingLabel,
  onConfirm,
  onClose,
}: ConfirmDialogProps) {
  const titleId = useId();
  const busy = pending || isSubmitting;
  const danger = isDanger(variant, confirmVariant);
  const body = description ?? message ?? "";
  const panelRef = useRef<HTMLDivElement>(null);
  const previouslyFocused = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open || typeof document === "undefined") {
      return;
    }
    previouslyFocused.current = (document.activeElement as HTMLElement) ?? null;
    const t = window.setTimeout(() => {
      panelRef.current?.querySelector<HTMLElement>("button:not([disabled])")?.focus();
    }, 0);
    return () => window.clearTimeout(t);
  }, [open]);

  useEffect(() => {
    if (!open) {
      previouslyFocused.current?.focus?.();
    }
  }, [open]);

  useEffect(() => {
    if (!open) {
      return;
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) {
        e.stopPropagation();
        onClose();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, busy, onClose]);

  if (!open || typeof document === "undefined") {
    return null;
  }

  const handleConfirm = () => {
    if (closeOnSuccessfulConfirm) {
      void (async () => {
        try {
          await Promise.resolve(onConfirm());
          onClose();
        } catch {
          /* parent surfaces error */
        }
      })();
      return;
    }
    void Promise.resolve(onConfirm()).catch(() => undefined);
  };

  const confirmButtonLabel = busy
    ? isSubmitting
      ? (submittingLabel ?? "Please wait…")
      : "Please wait…"
    : confirmLabel;

  return createPortal(
    <div
      className="fixed inset-0 z-[110] flex items-end justify-center bg-black/45 p-4 backdrop-blur-[1px] sm:items-center"
      aria-modal="true"
      role="dialog"
      aria-labelledby={titleId}
      tabIndex={-1}
      onClick={() => {
        if (!busy) {
          onClose();
        }
      }}
      onKeyDown={(e) => {
        if (!busy && e.key === "Escape") {
          e.stopPropagation();
          onClose();
        }
      }}
    >
      <div
        ref={panelRef}
        className="w-full max-w-md rounded-2xl border border-outlineVariant bg-surfaceLow shadow-xl shadow-black/10"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 border-b border-outlineVariant px-5 py-4">
          <h2 id={titleId} className="text-lg font-semibold text-onSurface">
            {title}
          </h2>
          <IconTooltipWrap
            tooltipId={`confirm-dialog-dismiss-${titleId}`}
            heading="Close"
            description="Dismiss this dialog without confirming."
          >
            <button
              type="button"
              className="shrink-0 rounded-lg p-2 !text-primary-700 hover:bg-surfaceContainer hover:!text-primary-800 disabled:opacity-50"
              aria-describedby={`confirm-dialog-dismiss-${titleId}`}
              aria-label="Close"
              disabled={busy}
              onClick={() => onClose()}
            >
              <CloseIcon className="h-5 w-5" />
            </button>
          </IconTooltipWrap>
        </div>
        <div className={cn("px-5 py-4 text-sm leading-relaxed text-onSurfaceVariant")}>{body}</div>
        <div className="flex flex-wrap justify-end gap-2 border-t border-outlineVariant px-5 py-4">
          <Button
            type="button"
            variant="outline"
            size="md"
            disabled={busy}
            onClick={() => onClose()}
          >
            {cancelLabel}
          </Button>
          <Button
            type="button"
            variant={danger ? "danger" : "primary"}
            size="md"
            disabled={busy || confirmDisabled}
            onClick={handleConfirm}
          >
            {confirmButtonLabel}
          </Button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
