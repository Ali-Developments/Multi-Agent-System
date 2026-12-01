import { Check, X } from "lucide-react";
import { AI_DOES, AI_NEVER } from "../lib/capabilities";

/** What the AI does and never does: two ruled lists side by side. */
export function AiScope() {
  return (
    <div className="scope">
      <section className="scope-col" aria-labelledby="scope-does">
        <h3 id="scope-does" className="scope-title">
          The AI does
        </h3>
        <ul className="scope-list">
          {AI_DOES.map((line) => (
            <li key={line}>
              <Check className="icon" aria-hidden="true" />
              {line}
            </li>
          ))}
        </ul>
      </section>
      <section className="scope-col" aria-labelledby="scope-never">
        <h3 id="scope-never" className="scope-title">
          The AI never
        </h3>
        <ul className="scope-list">
          {AI_NEVER.map((line) => (
            <li key={line}>
              <X className="icon" aria-hidden="true" />
              {line}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
