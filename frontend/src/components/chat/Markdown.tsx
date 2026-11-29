import { useState, type ComponentPropsWithoutRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeHighlight from 'rehype-highlight';
import 'highlight.js/styles/github-dark.css';
function CodeBlock({ children, ...props }: ComponentPropsWithoutRef<'pre'>) {
  const [copied, setCopied] = useState(false);
  return <div className="code-block"><button type="button" className="code-copy" onClick={async e => { const code = e.currentTarget.parentElement?.querySelector('pre')?.textContent; if (code) { try { await navigator.clipboard.writeText(code); setCopied(true); } catch { setCopied(false); } } }}>{copied ? 'Copied' : 'Copy code'}</button><pre {...props}>{children}</pre></div>;
}
export function Markdown({ text }: { text: string }) { return <div className="markdown"><ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]} components={{ pre: CodeBlock, a: ({ children, ...props }) => <a {...props} target="_blank" rel="noreferrer">{children}</a> }}>{text}</ReactMarkdown></div>; }
