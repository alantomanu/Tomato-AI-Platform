import type { ReactNode } from "react";
import { Badge, type BadgeVariant } from "./Badge";

/** Semantic pipeline / ingestion status — pairs icon + label so state is not hue-only. */
export interface StatusPillProps {
  label: string;
  variant: BadgeVariant;
  icon?: ReactNode;
}

export function StatusPill({ label, variant, icon }: StatusPillProps) {
  return (
    <Badge variant={variant} icon={icon}>
      {label}
    </Badge>
  );
}
