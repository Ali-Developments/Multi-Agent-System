import { Check, Copy } from "lucide-react";
import { useRef, useState } from "react";
import { playSound } from "../../lib/sound";
import { Button } from "./Button";

/** A command to copy: mono text on Surface with a Copy button. The result is announced politely. */
export function CopyBlock({ label, text }: { label: string; text: string }) {
  const [copied, setCopied] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<number>(0);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("copied");
      playSound("tap");
    } catch {
      setCopied("failed");
    }
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setCopied("idle"), 2500);
  }

  return (
    <div className="copy-block">
      <code className="copy-text" aria-label={label}>
        {text}
      </code>
      <Button
        onClick={copy}
        icon={
          copied === "copied" ? (
            <Check className="icon" aria-hidden="true" />
          ) : (
            <Copy className="icon" aria-hidden="true" />
          )
        }
      >
        Copy
      </Button>
      <span className="sr-only" role="status">
        {copied === "copied" ? "Copied" : copied === "failed" ? "Could not copy. Select the text and copy it." : ""}
      </span>
      {copied === "failed" && <span className="field-hint">Could not copy. Select the text and copy it.</span>}
    </div>
  );
}
