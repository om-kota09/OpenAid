import type { Category } from "@/lib/api";

type IconProps = { className?: string };

function Svg({ className = "size-6", children }: IconProps & { children: React.ReactNode }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      {children}
    </svg>
  );
}

const CATEGORY_PATHS: Record<Category, React.ReactNode> = {
  legal: (
    <>
      <path d="M12 3.5v17M7 20.5h10M5 7h14M12 5.2 12 7" />
      <path d="m5 7-2.5 6a2.8 2.8 0 0 0 5 0L5 7ZM19 7l-2.5 6a2.8 2.8 0 0 0 5 0L19 7Z" />
    </>
  ),
  health: (
    <path d="M12 20s-7.5-4.4-7.5-10A4.3 4.3 0 0 1 12 7.4 4.3 4.3 0 0 1 19.5 10c0 5.6-7.5 10-7.5 10ZM8 12h2l1-2 2 4 1-2h2" />
  ),
  employment: (
    <>
      <rect x="3.5" y="7.5" width="17" height="12" rx="2" />
      <path d="M9 7.5V6a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 6v1.5M3.5 12.5h17" />
    </>
  ),
  language_learning: (
    <>
      <path d="M4 5.5h9a1.5 1.5 0 0 1 1.5 1.5v5a1.5 1.5 0 0 1-1.5 1.5H9l-3 2.5v-2.5H4A1.5 1.5 0 0 1 2.5 12V7A1.5 1.5 0 0 1 4 5.5Z" />
      <path d="M17.5 9.5H20a1.5 1.5 0 0 1 1.5 1.5v5A1.5 1.5 0 0 1 20 17.5h-1V20l-3-2.5h-3.5a1.5 1.5 0 0 1-1.5-1.5v-.5" />
    </>
  ),
  housing: (
    <>
      <path d="M3.5 11 12 4l8.5 7" />
      <path d="M5.5 9.5v10h13v-10M10 19.5v-5h4v5" />
    </>
  ),
  food: (
    <>
      <path d="M3.5 12h17a8.5 8.5 0 0 1-17 0Z" />
      <path d="M9 8.5c0-1.5 1-2 1-3.5M13 8.5c0-1.5 1-2 1-3.5" />
    </>
  ),
  benefits: (
    <>
      <rect x="5" y="3.5" width="14" height="17" rx="2" />
      <path d="M8.5 8h7M8.5 11.5h7M8.5 15h4" />
    </>
  ),
  safety: (
    <>
      <path d="M12 3.5 5 6v5.5c0 4.3 3 7.7 7 9 4-1.3 7-4.7 7-9V6l-7-2.5Z" />
      <path d="m9 12 2 2 4-4" />
    </>
  ),
};

export function CategoryIcon({ category, className }: IconProps & { category: Category }) {
  return <Svg className={className}>{CATEGORY_PATHS[category]}</Svg>;
}

export function SearchIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="11" cy="11" r="6.5" />
      <path d="m20 20-4.4-4.4" />
    </Svg>
  );
}

export function ListIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M9 6.5h11M9 12h11M9 17.5h11" />
      <path d="m3.5 6.5 1 1 2-2M3.5 12l1 1 2-2M3.5 17.5l1 1 2-2" />
    </Svg>
  );
}

export function ChatIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M5 4.5h14A1.5 1.5 0 0 1 20.5 6v9a1.5 1.5 0 0 1-1.5 1.5h-7l-4.5 3.5v-3.5H5A1.5 1.5 0 0 1 3.5 15V6A1.5 1.5 0 0 1 5 4.5Z" />
      <path d="M8 9h8M8 12.5h5" />
    </Svg>
  );
}

export function ArrowIcon({ className = "size-4" }: IconProps) {
  return (
    <Svg className={`${className} rtl:-scale-x-100`}>
      <path d="M5 12h14M13 6l6 6-6 6" />
    </Svg>
  );
}

export function PinIcon({ className = "size-4" }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z" />
      <circle cx="12" cy="10" r="2.3" />
    </Svg>
  );
}

export function ClockIcon({ className = "size-4" }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7.5V12l3 2" />
    </Svg>
  );
}

export function CheckIcon({ className = "size-4" }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m5 12.5 4.5 4.5L19 7.5" />
    </Svg>
  );
}

export function LanguageIcon({ className = "size-4" }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M4 5.5h8M8 4v1.5c0 3.5-1.8 6.3-4.5 7.5M5.5 9c1 1.8 2.8 3.3 5 4" />
      <path d="m12 20 4-9 4 9M13.4 17h5.2" />
    </Svg>
  );
}

export function DoorIcon({ className = "size-4" }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M5.5 20.5h13M7 20.5v-16h10v16" />
      <circle cx="14" cy="12.5" r="0.6" fill="currentColor" />
    </Svg>
  );
}

export function RouteIcon({ className = "size-4" }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="6" cy="18" r="2" />
      <circle cx="18" cy="6" r="2" />
      <path d="M8 18h6.5a3.5 3.5 0 0 0 0-7h-5a3.5 3.5 0 0 1 0-7H16" />
    </Svg>
  );
}

export function UserIcon({ className = "size-5" }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="12" cy="8.5" r="3.5" />
      <path d="M5 20c.8-3.6 3.6-5.5 7-5.5s6.2 1.9 7 5.5" />
    </Svg>
  );
}
