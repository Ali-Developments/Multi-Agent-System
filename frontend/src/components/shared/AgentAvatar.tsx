import type { AgentRole } from "../../types/api";
import { AGENT_DIRECTORY } from "../../design-system/tokens";
import {
  Briefcase,
  Kanban,
  Terminal,
  ShieldCheck,
} from "lucide-react";

const ROLE_ICON: Record<AgentRole, typeof Terminal> = {
  client: Briefcase,
  pm: Kanban,
  senior: Terminal,
  qa: ShieldCheck,
};

interface AgentAvatarProps {
  role: AgentRole;
  size?: "sm" | "md" | "lg";
  showOnline?: boolean;
  isSpeaking?: boolean;
}

export function AgentAvatar({
  role,
  size = "md",
  showOnline = false,
  isSpeaking = false,
}: AgentAvatarProps) {
  const identity = AGENT_DIRECTORY[role];
  const Icon = ROLE_ICON[role];

  const boxSize =
    size === "sm"
      ? "h-7 w-7 rounded-md"
      : size === "lg"
      ? "h-12 w-12 rounded-xl"
      : "h-9 w-9 rounded-lg";

  const iconSize = size === "sm" ? "h-3.5 w-3.5" : size === "lg" ? "h-6 w-6" : "h-4 w-4";

  return (
    <div className="relative inline-flex shrink-0 items-center justify-center">
      <div
        className={`${boxSize} flex items-center justify-center border ${identity.badgeBorder} ${identity.badgeBg} ${identity.badgeText} transition-transform duration-150 ${
          isSpeaking ? "ring-2 ring-emerald-400/70 scale-105" : ""
        }`}
        aria-hidden="true"
      >
        <Icon className={iconSize} />
      </div>
      {showOnline ? (
        <span
          className={`absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-[#0A0D12] ${
            isSpeaking ? "bg-emerald-400 animate-ping" : identity.dotClass
          }`}
          aria-hidden="true"
        />
      ) : null}
    </div>
  );
}

