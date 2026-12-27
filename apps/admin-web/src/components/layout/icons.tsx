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

export function MenuIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M4 6h16" />
      <path d="M4 12h16" />
      <path d="M4 18h16" />
    </svg>
  );
}

export function CloseIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M6 6l12 12" />
      <path d="M6 18L18 6" />
    </svg>
  );
}

export function ChevronLeftIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M15 6l-6 6 6 6" />
    </svg>
  );
}

/** Back / navigate up (line arrow). */
export function ArrowLeftIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M19 12H5" />
      <path d="M12 19l-7-7 7-7" />
    </svg>
  );
}

export function ChevronRightIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M9 6l6 6-6 6" />
    </svg>
  );
}

export function ChevronDownIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M6 9l6 6 6-6" />
    </svg>
  );
}

export function HomeIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M3 11l9-8 9 8" />
      <path d="M5 10v10h14V10" />
      <path d="M10 20v-6h4v6" />
    </svg>
  );
}

export function GridIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <rect x="3.5" y="3.5" width="7" height="7" rx="1.5" />
      <rect x="13.5" y="3.5" width="7" height="4" rx="1.5" />
      <rect x="13.5" y="10.5" width="7" height="10" rx="1.5" />
      <rect x="3.5" y="13.5" width="7" height="7" rx="1.5" />
    </svg>
  );
}

export function UsersIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M22 21v-2a4 4 0 00-3-3.87" />
      <path d="M16 3.13a4 4 0 010 7.75" />
    </svg>
  );
}

export function ClipboardIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <rect x="8" y="3" width="8" height="4" rx="1" />
      <path d="M16 5h2a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2V7a2 2 0 012-2h2" />
      <path d="M9 12h6" />
      <path d="M9 16h6" />
    </svg>
  );
}

/** Success / completed step. */
export function CheckCircleIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M9 12l2 2 4-4" />
    </svg>
  );
}

export function BookOpenIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M12 6.5v13" />
      <path d="M12 6.5C10 5 7.5 4.5 4 4.5v13c3.5 0 6 .5 8 2" />
      <path d="M12 6.5C14 5 16.5 4.5 20 4.5v13c-3.5 0-6 .5-8 2" />
    </svg>
  );
}

export function BooksIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <rect x="3.5" y="4" width="4" height="16" rx="1" />
      <rect x="9.5" y="4" width="4" height="16" rx="1" />
      <path d="M17.2 5.4l2.9.8a1 1 0 01.7 1.22l-3 11.2a1 1 0 01-1.22.7l-2.9-.78a1 1 0 01-.7-1.22l3-11.2a1 1 0 011.22-.72z" />
    </svg>
  );
}

export function ChartIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M3 3v18h18" />
      <path d="M7 14l4-4 4 4 5-6" />
    </svg>
  );
}

/** Request traces / activity timeline. */
export function ActivityIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M3 12h3l2.5-6 4 12 2.5-6H21" />
    </svg>
  );
}

/** Token usage and spend. */
export function WalletIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <rect x="3" y="6" width="18" height="13" rx="2" />
      <path d="M3 10h18" />
      <path d="M16 14.5h2" />
    </svg>
  );
}

/** Eval comparison / scored run. */
export function ClipboardCheckIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <rect x="8" y="3" width="8" height="4" rx="1" />
      <path d="M16 5h2a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2V7a2 2 0 012-2h2" />
      <path d="M9 13.5l2 2 4-4" />
    </svg>
  );
}

export function SettingsIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 11-2.83 2.83l-.06-.06A1.65 1.65 0 0015 19.4a1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 11-2.83-2.83l.06-.06A1.65 1.65 0 004.6 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 112.83-2.83l.06.06A1.65 1.65 0 009 4.6a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51a1.65 1.65 0 001.82-.33l.06-.06a2 2 0 112.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z" />
    </svg>
  );
}

export function LogoutIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4" />
      <path d="M16 17l5-5-5-5" />
      <path d="M21 12H9" />
    </svg>
  );
}

/** Edit / change roles (invitations, users). */
export function PencilSquareIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M12 20h9" />
      <path d="M16.5 3.5l4 4L8 20H4v-4L16.5 3.5z" />
    </svg>
  );
}

/** Resend email / refresh link. */
export function ArrowPathIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M21 12a9 9 0 00-9-9 9.75 9.75 0 00-6.74 2.74L3 8" />
      <path d="M3 3v5h5" />
      <path d="M3 12a9 9 0 009 9 9.75 9.75 0 006.74-2.74L21 16" />
      <path d="M16 16h5v5" />
    </svg>
  );
}

/** Education / training (generic cap icon). */
export function AcademicCapIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M2 11L12 6l10 5-10 5-10-5z" />
      <path d="M6 12v4c0 1.5 2 2.5 6 2.5s6-1 6-2.5v-4" />
    </svg>
  );
}

/** Plain plus (no ring). Use on solid circular buttons so the cross stays legible at 16px. */
export function PlusIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M12 5v14" />
      <path d="M5 12h14" />
    </svg>
  );
}

/** Create / add (ring + cross). Circle is drawn first so the plus paints on top at small sizes. */
export function PlusCircleIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 9v6" />
      <path d="M9 12h6" />
    </svg>
  );
}

/** Upload file (e.g. a document bundle). */
export function UploadIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" />
      <path d="M17 8l-5-5-5 5" />
      <path d="M12 3v12" />
    </svg>
  );
}

/** View / inspect (read-only). */
export function EyeIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

/** Hide secret / mask value (eye with strike). */
export function EyeSlashIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7z" />
      <circle cx="12" cy="12" r="3" />
      <path d="M3 3l18 18" />
    </svg>
  );
}

/** Document / text file. */
export function DocumentTextIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
      <path d="M14 2v6h6" />
      <path d="M9 13h6" />
      <path d="M9 17h4" />
    </svg>
  );
}

/** Duplicate document / copy. */
export function DocumentDuplicateIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M16 4h2a2 2 0 012 2v2" />
      <path d="M8 4H6a2 2 0 00-2 2v14a2 2 0 002 2h8a2 2 0 002-2v-2" />
      <path d="M10 4v4h4" />
      <path d="M18 8v10a2 2 0 01-2 2h-2" />
    </svg>
  );
}

/** Stacked pages / multiple documents. */
export function RectangleStackIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M6 4h12a2 2 0 012 2v1H4V6a2 2 0 012-2z" />
      <path d="M4 9h16v9a2 2 0 01-2 2H6a2 2 0 01-2-2V9z" />
      <path d="M8 14h8" />
      <path d="M8 17h5" />
    </svg>
  );
}

/** Chat / feedback thread. */
export function ChatBubbleLeftEllipsisIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M8.625 12a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H8.25m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H12m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0h-.375M21 12c0 4.556-4.03 8.25-9 8.25a9.764 9.764 0 01-2.555-.337A5.972 5.972 0 015.41 20.97a5.969 5.969 0 01-.474-.065 4.48 4.48 0 00.978-2.025c.09-.457-.133-.901-.467-1.226C3.93 16.178 3 14.189 3 12c0-4.556 4.03-8.25 9-8.25s9 3.694 9 8.25z" />
    </svg>
  );
}

/** Submit / send message. */
export function PaperAirplaneIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M6 12L3.269 3.126A59.768 59.768 0 0121.485 12 59.77 59.77 0 013.27 20.876L5.999 12zm0 0h7.5" />
    </svg>
  );
}

/** Invite or assign a person. */
export function UserPlusIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M19 8v6" />
      <path d="M22 11h-6" />
    </svg>
  );
}

/** Revoke / cancel invitation. */
export function TrashIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M3 6h18" />
      <path d="M8 6V4a2 2 0 012-2h4a2 2 0 012 2v2" />
      <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6" />
      <path d="M10 11v6" />
      <path d="M14 11v6" />
    </svg>
  );
}

/** Pause / deactivate. */
export function PauseIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <rect x="7" y="5" width="3.5" height="14" rx="1" />
      <rect x="13.5" y="5" width="3.5" height="14" rx="1" />
    </svg>
  );
}

/** Play / activate. */
export function PlayIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M8 5.5v13L19 12 8 5.5z" />
    </svg>
  );
}

export function SearchIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <circle cx="11" cy="11" r="6.5" />
      <path d="M20 20l-4-4" />
    </svg>
  );
}

/** API keys / integrations. */
export function KeysIcon(props: IconProps) {
  return (
    <svg {...defaultProps} {...props}>
      <path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4" />
    </svg>
  );
}
