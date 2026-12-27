"use client";

import { useCallback, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

const VIEWPORT_PAD_PX = 8;

const TOOLTIP_SURFACE =
  "pointer-events-none z-[60] rounded-lg border border-outlineVariant bg-surfaceLow px-3 py-2 text-left text-xs shadow-lg transition-opacity duration-150 ease-out motion-reduce:transition-none";

const TOOLTIP_VISIBILITY_FLOATING = "visible opacity-100";

const TOOLTIP_VISIBILITY_ANCHORED =
  "invisible absolute left-1/2 top-full mt-2 -translate-x-1/2 opacity-0 group-hover:visible group-focus-within:visible group-hover:opacity-100 group-focus-within:opacity-100";

/** Width caps + wrapping so long copy stays readable and inside the viewport horizontally. */
const TOOLTIP_SIZE =
  "max-w-[min(20rem,calc(100vw-2rem))] min-w-0 w-max whitespace-normal break-words [overflow-wrap:anywhere]";

export type IconTooltipWrapProps = {
  readonly tooltipId: string;
  readonly heading: string;
  readonly description?: string;
  /** Merged onto the outer wrapper (e.g. absolute positioning for overlay controls). */
  readonly className?: string;
  readonly children: ReactNode;
};

function clampTooltipLeft(args: {
  readonly triggerCenterX: number;
  readonly tooltipWidth: number;
  readonly viewportWidth: number;
}): number {
  const half = args.tooltipWidth / 2;
  let left = args.triggerCenterX - half;
  const minLeft = VIEWPORT_PAD_PX;
  const maxLeft = args.viewportWidth - VIEWPORT_PAD_PX - args.tooltipWidth;
  if (maxLeft < minLeft) {
    return Math.max(minLeft, (args.viewportWidth - args.tooltipWidth) / 2);
  }
  return Math.max(minLeft, Math.min(left, maxLeft));
}

/**
 * Wraps an icon-only control so a styled tooltip appears on hover and keyboard focus
 * (`group-hover` / `group-focus-within`). Pair with `aria-describedby={tooltipId}` on the control.
 *
 * Tooltip position is clamped to the viewport so text stays visible when the trigger sits
 * at the left or right edge of the screen.
 */
export function IconTooltipWrap({
  tooltipId,
  heading,
  description,
  className,
  children,
}: IconTooltipWrapProps) {
  const triggerRef = useRef<HTMLSpanElement>(null);
  const tooltipRef = useRef<HTMLSpanElement>(null);
  const tooltipActiveRef = useRef(false);
  const measureGenerationRef = useRef(0);
  const [fixedStyle, setFixedStyle] = useState<CSSProperties | null>(null);

  const measureAndPosition = useCallback(() => {
    const trigger = triggerRef.current;
    const tip = tooltipRef.current;
    if (!trigger || !tip) return;

    const gen = ++measureGenerationRef.current;

    const run = () => {
      if (gen !== measureGenerationRef.current) return;
      const tr = trigger.getBoundingClientRect();
      const tipRect = tip.getBoundingClientRect();
      const vw = window.innerWidth;
      const tipW = Math.max(tipRect.width, 1);
      const centerX = tr.left + tr.width / 2;
      const left = clampTooltipLeft({
        triggerCenterX: centerX,
        tooltipWidth: tipW,
        viewportWidth: vw,
      });
      const top = tr.bottom + VIEWPORT_PAD_PX;
      tooltipActiveRef.current = true;
      setFixedStyle({
        position: "fixed",
        top,
        left,
        transform: "none",
      });
    };

    requestAnimationFrame(() => {
      requestAnimationFrame(run);
    });
  }, []);

  const clearPosition = useCallback(() => {
    measureGenerationRef.current += 1;
    tooltipActiveRef.current = false;
    setFixedStyle(null);
  }, []);

  useLayoutEffect(() => {
    const onScrollOrResize = () => {
      if (!tooltipActiveRef.current) return;
      measureAndPosition();
    };
    window.addEventListener("resize", onScrollOrResize);
    window.addEventListener("scroll", onScrollOrResize, true);
    return () => {
      window.removeEventListener("resize", onScrollOrResize);
      window.removeEventListener("scroll", onScrollOrResize, true);
    };
  }, [measureAndPosition]);

  return (
    <span
      ref={triggerRef}
      className={["group relative inline-flex shrink-0", className].filter(Boolean).join(" ")}
      onPointerEnter={measureAndPosition}
      onPointerLeave={clearPosition}
      onPointerDownCapture={clearPosition}
      onClickCapture={clearPosition}
      onFocusCapture={measureAndPosition}
      onBlurCapture={clearPosition}
    >
      {children}
      <span
        ref={tooltipRef}
        id={tooltipId}
        role="tooltip"
        style={fixedStyle ?? undefined}
        className={[TOOLTIP_SURFACE, TOOLTIP_SIZE, fixedStyle ? TOOLTIP_VISIBILITY_FLOATING : TOOLTIP_VISIBILITY_ANCHORED].join(
          " ",
        )}
      >
        <span className="block font-semibold text-onSurface">{heading}</span>
        {description ? (
          <span className="mt-1 block font-normal leading-snug text-onSurfaceVariant">{description}</span>
        ) : null}
      </span>
    </span>
  );
}
