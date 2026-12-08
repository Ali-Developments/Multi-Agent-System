import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** Agent replies are Markdown. dir="auto" keeps Arabic replies right-to-left. */
export function AgentText({ children }: { children: string | undefined }) {
  return (
    <div className="agent-text" dir="auto">
      <Markdown remarkPlugins={[remarkGfm]}>{children ?? ""}</Markdown>
    </div>
  );
}
