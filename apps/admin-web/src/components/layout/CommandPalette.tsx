"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { createPortal } from "react-dom";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { filterCommands, getAdminCommands } from "@/components/layout/adminCommands";
import { cn, Input } from "@fsdp/ui";

export interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
}

export function CommandPalette({ open, onClose }: CommandPaletteProps) {
  const tNav = useTranslations("nav");
  const router = useRouter();
  const inputId = useId();
  const [query, setQuery] = useState("");
  const [highlight, setHighlight] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);

  const all = useMemo(() => getAdminCommands(), []);
  const filtered = useMemo(() => filterCommands(query, all), [all, query]);

  useEffect(() => {
    if (open) {
      setQuery("");
      setHighlight(0);
    }
  }, [open]);

  const run = useCallback(
    (index: number) => {
      const cmd = filtered[index];
      if (!cmd) {
        return;
      }
      cmd.run(router);
      onClose();
    },
    [filtered, onClose, router],
  );

  useEffect(() => {
    if (!open) {
      return;
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setHighlight((h) => Math.min(filtered.length - 1, h + 1));
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setHighlight((h) => Math.max(0, h - 1));
        return;
      }
      if (e.key === "Enter") {
        e.preventDefault();
        run(highlight);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, filtered.length, highlight, onClose, run]);

  useEffect(() => {
    setHighlight(0);
  }, [query]);

  useEffect(() => {
    if (!open) {
      return;
    }
    if (highlight > filtered.length - 1) {
      setHighlight(Math.max(0, filtered.length - 1));
    }
  }, [filtered.length, highlight, open]);

  useEffect(() => {
    if (!open) {
      return;
    }
    const el = listRef.current?.querySelector<HTMLElement>(`[data-command-index="${highlight}"]`);
    el?.scrollIntoView({ block: "nearest" });
  }, [highlight, open, filtered]);

  if (!open || typeof document === "undefined") {
    return null;
  }

  let prevGroup: string | null = null;

  return createPortal(
    <div
      className="fixed inset-0 z-[130] flex items-start justify-center bg-black/45 p-4 pt-[15vh] backdrop-blur-[1px]"
      aria-modal="true"
      role="dialog"
      aria-label={tNav("command_palette")}
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg rounded-2xl border border-outlineVariant bg-surfaceLow shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="border-b border-outlineVariant px-4 py-3">
          <label htmlFor={inputId} className="sr-only">
            {tNav("search_commands")}
          </label>
          <Input
            id={inputId}
            autoFocus
            placeholder={tNav("command_palette_placeholder")}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="min-h-11"
          />
          <p className="mt-2 text-xs text-onSurfaceVariant">
            <kbd className="rounded border border-outlineVariant bg-surfaceContainer px-1.5 py-0.5 font-mono text-xs">
              ⌘K
            </kbd>{" "}
            /{" "}
            <kbd className="rounded border border-outlineVariant bg-surfaceContainer px-1.5 py-0.5 font-mono text-xs">
              Ctrl K
            </kbd>{" "}
            — arrows & Enter
          </p>
        </div>
        <div
          ref={listRef}
          role="listbox"
          className="max-h-[min(50vh,360px)] overflow-y-auto py-2"
        >
          {filtered.length === 0 ? (
            <div className="px-4 py-6 text-center text-sm text-onSurfaceVariant">{tNav("no_matches")}</div>
          ) : (
            filtered.map((cmd, idx) => {
              const showHeading = cmd.group !== prevGroup;
              prevGroup = cmd.group;
              const active = idx === highlight;
              return (
                <div key={cmd.id}>
                  {showHeading ? (
                    <p className="px-4 pb-1 pt-2 text-xs font-semibold uppercase tracking-wide text-onSurfaceVariant first:pt-0">
                      {cmd.group}
                    </p>
                  ) : null}
                  <button
                    id={`cmd-${cmd.id}`}
                    type="button"
                    role="option"
                    aria-selected={active}
                    data-command-index={idx}
                    className={cn(
                      "flex w-full px-4 py-2.5 text-left text-sm font-medium transition-colors",
                      active ? "bg-primary-50 text-primary-900" : "text-onSurface hover:bg-surfaceContainer",
                    )}
                    onMouseEnter={() => setHighlight(idx)}
                    onClick={() => run(idx)}
                  >
                    {cmd.label}
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>,
    document.body,
  );
}
