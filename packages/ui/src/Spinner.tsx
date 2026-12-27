import { cn } from "./lib/cn";

export interface SpinnerProps {
  className?: string;
  label?: string;
}

/** Accessible loading spinner — pair with screen-reader label when used alone. */
export function Spinner({ className, label }: SpinnerProps) {
  return (
    <>
      <div
        className={cn(
          "h-10 w-10 animate-spin rounded-full border-2 border-primary-200 border-t-primary-600",
          className,
        )}
        aria-hidden={label ? undefined : true}
      />
      {label ? <span className="sr-only">{label}</span> : null}
    </>
  );
}
