import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

const defaultProps: IconProps = {
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.75,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
  focusable: false,
};

export function CloseIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M6 6l12 12" />
      <path d="M6 18L18 6" />
    </svg>
  );
}
