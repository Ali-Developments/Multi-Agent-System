import { Check, Copy } from "lucide-react";
import { Children, isValidElement, useEffect, useRef, useState, type ReactNode } from "react";
import Markdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";
import { playSound } from "../lib/sound";

/** The plain text inside a rendered code block, for the copy button. */
function textOf(node: ReactNode): string {
  if (typeof node === "string") return node;
  if (Array.isArray(node)) return node.map(textOf).join("");
  if (isValidElement<{ children?: ReactNode }>(node)) return textOf(node.props.children);
  return "";
}

function CodeBlock({ children }: { children?: ReactNode }) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<number>(0);
  const code = Children.toArray(children)[0];
  const className = isValidElement<{ className?: string }>(code) ? (code.props.className ?? "") : "";
  const language = /language-([\w-]+)/.exec(className)?.[1];

  async function copy() {
    try {
      await navigator.clipboard.writeText(textOf(children).replace(/\n$/, ""));
      setCopied(true);
      playSound("tap");
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => setCopied(false), 2000);
    } catch {
      /* clipboard blocked: the text is still selectable */
    }
  }

  return (
    <div className="codeblock">
      <div className="codeblock-bar">
        <span className="mono">{language ?? "code"}</span>
        <button type="button" className="codeblock-copy" onClick={copy} aria-label="Copy code">
          {copied ? <Check className="icon" aria-hidden="true" /> : <Copy className="icon" aria-hidden="true" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre>{children}</pre>
    </div>
  );
}

const REDUCED_MOTION = "(prefers-reduced-motion: reduce)";

/**
 * Reveals text a little at a time, ending on the full reply. The server sends a reply only after it is
 * checked, so this is presentation only: nothing is shown that the server has not already validated.
 */
function useReveal(text: string, enabled: boolean) {
  const [shown, setShown] = useState(enabled ? 0 : text.length);
  useEffect(() => {
    if (!enabled || document.hidden || window.matchMedia(REDUCED_MOTION).matches) {
      setShown(text.length);
      return;
    }
    const duration = Math.min(2200, Math.max(500, text.length * 9));
    const start = performance.now();
    let frame = 0;
    // Animation frames stop while the tab is hidden, so a timer makes sure the full reply always shows.
    const finish = window.setTimeout(() => setShown(text.length), duration + 300);
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      setShown(Math.ceil(text.length * progress));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      window.clearTimeout(finish);
    };
  }, [text, enabled]);
  return shown;
}

/**
 * Agent replies are Markdown. dir="auto" keeps Arabic replies right-to-left.
 * `reveal` is read once, when the message first appears, so a reply that is already on screen never replays.
 */
export function AgentText({ children, reveal = false }: { children: string | undefined; reveal?: boolean }) {
  const text = children ?? "";
  const [animate] = useState(reveal);
  const shown = useReveal(text, animate);
  const done = shown >= text.length;
  return (
    <div className="agent-text" dir="auto" data-revealing={!done}>
      <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]} components={{ pre: CodeBlock }}>
        {done ? text : text.slice(0, shown)}
      </Markdown>
    </div>
  );
}
