/** The OpenAid mark: an open ring with a step leading out of it. Decorative; the name is always next to it. */
export function Logo({ className = "size-7" }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 28 28" className={`shrink-0 ${className}`}>
      <rect width="28" height="28" rx="8" fill="var(--color-primary)" />
      <path d="M18.6 9.4a6.5 6.5 0 1 0 1.9 4.6" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" />
      <circle cx="20.5" cy="8.5" r="2" fill="#fff" />
    </svg>
  );
}
