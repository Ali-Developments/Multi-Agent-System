import { Mark } from "../shell/Wordmark";

/** Full-area loading state: the mark, gently pulsing. */
export function Splash({ label }: { label: string }) {
  return (
    <div className="splash" role="status">
      <Mark />
      <span className="sr-only">{label}</span>
    </div>
  );
}
