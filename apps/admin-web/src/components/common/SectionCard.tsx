import type { ReactNode } from "react";

interface SectionCardProps {
  readonly title: string;
  readonly children: ReactNode;
}

/** Neutral card: white panel, soft radius, hairline outline — aligns with DESIGN.md + rule 17. */
export function SectionCard({ title, children }: SectionCardProps) {
  return (
    <section className="mt-6 rounded-2xl border border-outlineVariant bg-surfaceLow p-6 shadow-sm shadow-black/[0.04] ring-1 ring-black/[0.03] first:mt-0 sm:rounded-3xl sm:p-7">
      <h2 className="mt-0 text-lg font-semibold tracking-tight text-onSurface sm:text-xl">{title}</h2>
      <div className="mt-4 text-sm leading-relaxed text-onSurfaceVariant sm:text-base [&_strong]:text-onSurface">
        {children}
      </div>
    </section>
  );
}
