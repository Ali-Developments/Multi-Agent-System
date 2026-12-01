export type EvidenceType = "Static analysis" | "Document evidence" | "Executed test";

/** Reference to proof for a verdict, always shown with its type, e.g. "Static analysis" then `cache.py:58`. */
export function EvidenceRef({ type, reference }: { type: EvidenceType; reference: string }) {
  return (
    <span className="evidence">
      <span>{type}</span>
      <code className="evidence-ref">{reference}</code>
    </span>
  );
}
