import { Link } from "react-router-dom";

/** The mark is four seats around a table: the one shape that departs from the two radii. */
export function Mark() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" className="mark">
      <rect x="7" y="7" width="10" height="10" rx="1" stroke="currentColor" strokeWidth="1.5" />
      <rect x="10" y="1.5" width="4" height="3.5" rx="1" fill="currentColor" />
      <rect x="10" y="19" width="4" height="3.5" rx="1" fill="currentColor" />
      <rect x="1.5" y="10" width="3.5" height="4" rx="1" fill="currentColor" />
      <rect x="19" y="10" width="3.5" height="4" rx="1" fill="currentColor" />
    </svg>
  );
}

export function Wordmark({ className, to = "/" }: { className?: string; to?: string }) {
  return (
    <Link to={to} className={["wordmark", className].filter(Boolean).join(" ")} aria-label="DevSim AI, home">
      <Mark />
      <span>
        DevSim <span className="wordmark-ai">AI</span>
      </span>
    </Link>
  );
}
