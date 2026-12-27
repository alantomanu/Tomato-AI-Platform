"use client";

import type { HTMLAttributes, ReactNode, TdHTMLAttributes, ThHTMLAttributes } from "react";
import { cn } from "./lib/cn";

export function DataTableScroll({
  className,
  children,
  ...rest
}: HTMLAttributes<HTMLDivElement> & { children: ReactNode }) {
  return (
    <div
      className={cn(
        "flex min-h-0 min-w-0 flex-1 flex-col justify-start",
        className,
      )}
      {...rest}
    >
      <div className="h-fit w-full max-h-full min-w-0 overflow-x-auto overflow-y-auto overscroll-contain rounded-2xl border border-outlineVariant bg-surfaceLow shadow-sm [scrollbar-gutter:stable]">
        {children}
      </div>
    </div>
  );
}

export function DataTable({ className, children, ...rest }: HTMLAttributes<HTMLTableElement>) {
  return (
    <table
      className={cn("w-full min-w-[520px] border-collapse text-left text-sm text-onSurface", className)}
      {...rest}
    >
      {children}
    </table>
  );
}

export function DataTableHead({ className, children, ...rest }: HTMLAttributes<HTMLTableSectionElement>) {
  return (
    <thead
      className={cn(
        "sticky top-0 z-10 border-b border-outlineVariant bg-surfaceContainer/95 font-semibold text-onSurface backdrop-blur-sm",
        className,
      )}
      {...rest}
    >
      {children}
    </thead>
  );
}

export function DataTableBody({ className, ...rest }: HTMLAttributes<HTMLTableSectionElement>) {
  return <tbody className={cn("divide-y divide-outlineVariant", className)} {...rest} />;
}

export function DataTableRow({
  className,
  children,
  ...rest
}: HTMLAttributes<HTMLTableRowElement>) {
  return (
    <tr
      className={cn("border-b border-outlineVariant/80 transition-colors last:border-0 hover:bg-surfaceContainer/50", className)}
      {...rest}
    >
      {children}
    </tr>
  );
}

export function DataTableTh({ className, children, ...rest }: ThHTMLAttributes<HTMLTableCellElement>) {
  return (
    <th className={cn("border-r border-outlineVariant/60 px-4 py-3 text-left last:border-r-0", className)} {...rest}>
      {children}
    </th>
  );
}

export function DataTableTd({ className, children, ...rest }: TdHTMLAttributes<HTMLTableCellElement>) {
  return (
    <td className={cn("border-r border-outlineVariant/60 px-4 py-3 align-top last:border-r-0", className)} {...rest}>
      {children}
    </td>
  );
}

/** Stacked card list for narrow viewports — pair with a `md:hidden` / `hidden md:table` pattern in the parent. */
export function DataTableCardList({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return <ul className={cn("space-y-3 md:hidden", className)}>{children}</ul>;
}

export function DataTableCard({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <li
      className={cn(
        "rounded-2xl border border-outlineVariant bg-surfaceLow p-4 shadow-sm shadow-black/[0.03]",
        className,
      )}
    >
      {children}
    </li>
  );
}
