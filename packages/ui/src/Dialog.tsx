"use client";

import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import { useEffect, useId, useRef } from "react";
import { cn } from "./lib/cn";
import { IconTooltipWrap } from "./IconTooltipWrap";
import { CloseIcon } from "./icons/CloseIcon";

export interface DialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  titleId?: string;
  descriptionId?: string;
  /** Block closing via overlay / Escape while true */
  preventClose?: boolean;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
  /** z-index layer — confirm dialogs use 110 */
  zClass?: string;
}

/**
 * Modal shell: portal, Escape, focus return, basic focus trap on first open.
 * Prefer `ConfirmDialog` for destructive/confirm flows with standard chrome.
 */
export function Dialog({
  open,
  onClose,
  title,
  titleId: titleIdProp,
  descriptionId,
  preventClose = false,
  children,
  footer,
  className,
  zClass = "z-[110]",
}: DialogProps) {
  const autoTitleId = useId();
  const titleId = titleIdProp ?? autoTitleId;
  const panelRef = useRef<HTMLDivElement>(null);
  const previouslyFocused = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open || typeof document === "undefined") {
      return;
    }
    previouslyFocused.current = (document.activeElement as HTMLElement) ?? null;
    const t = window.setTimeout(() => {
      panelRef.current?.querySelector<HTMLElement>("button, [href], input, select, textarea")?.focus();
    }, 0);
    return () => window.clearTimeout(t);
  }, [open]);

  useEffect(() => {
    if (!open) {
      return;
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !preventClose) {
        e.stopPropagation();
        onClose();
      }
      if (e.key !== "Tab" || !panelRef.current) {
        return;
      }
      const focusable = panelRef.current.querySelectorAll<HTMLElement>(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
      );
      if (focusable.length === 0) {
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose, preventClose]);

  useEffect(() => {
    if (!open) {
      previouslyFocused.current?.focus?.();
    }
  }, [open]);

  if (!open || typeof document === "undefined") {
    return null;
  }

  return createPortal(
    <div
      className={cn(
        "fixed inset-0 flex items-end justify-center bg-black/45 p-4 backdrop-blur-[1px] sm:items-center",
        zClass,
      )}
      aria-modal="true"
      role="dialog"
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      tabIndex={-1}
      onClick={() => {
        if (!preventClose) {
          onClose();
        }
      }}
      onKeyDown={(e) => {
        if (!preventClose && e.key === "Escape") {
          e.stopPropagation();
          onClose();
        }
      }}
    >
      <div
        ref={panelRef}
        className={cn(
          "w-full max-w-md rounded-2xl border border-outlineVariant bg-surfaceLow shadow-xl shadow-black/10",
          className,
        )}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 border-b border-outlineVariant px-5 py-4">
          <h2 id={titleId} className="text-lg font-semibold text-onSurface">
            {title}
          </h2>
          <IconTooltipWrap
            tooltipId={`dialog-dismiss-${titleId}`}
            heading="Close"
            description="Dismiss this dialog."
          >
            <button
              type="button"
              className="shrink-0 rounded-lg p-2 !text-primary-700 hover:bg-surfaceContainer hover:!text-primary-800 disabled:opacity-50"
              aria-describedby={`dialog-dismiss-${titleId}`}
              aria-label="Close"
              disabled={preventClose}
              onClick={() => onClose()}
            >
              <CloseIcon className="h-5 w-5" />
            </button>
          </IconTooltipWrap>
        </div>
        {children}
        {footer ? (
          <div className="border-t border-outlineVariant px-5 py-4">{footer}</div>
        ) : null}
      </div>
    </div>,
    document.body,
  );
}
