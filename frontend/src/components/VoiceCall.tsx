import { useQueryClient } from "@tanstack/react-query";
import { Room, RoomEvent, Track } from "livekit-client";
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import type { AgentRole } from "../types/api";
import { Button } from "./ui";

type Phase = "closed" | "choosing" | "connecting" | "live";

const AGENT_STATUS: Record<string, string> = {
  listening: "Listening… speak now",
  thinking: "Thinking…",
  speaking: "Speaking…",
};

/** Corner button that opens a LiveKit voice call with one of the four agents. */
export function VoiceCall({
  sessionId,
  roles,
  suggested,
  ringing,
}: {
  sessionId: string;
  roles: { id: AgentRole; label: string }[];
  suggested?: AgentRole;
  /** An agent who is waiting for the learner; `id` changes per attempt so a declined call stays declined. */
  ringing?: { role: AgentRole; id: string };
}) {
  const client = useQueryClient();
  const [phase, setPhase] = useState<Phase>("closed");
  const [role, setRole] = useState<AgentRole>("senior");
  const [joined, setJoined] = useState(false);
  // LiveKit's agent reports initializing, listening, thinking or speaking.
  const [agentState, setAgentState] = useState("");
  const [muted, setMuted] = useState(false);
  const [error, setError] = useState("");
  const [dismissed, setDismissed] = useState<string[]>([]);
  // Another agent can ring while a call is still open; answering ends the current one.
  const busyWithSame = (phase === "connecting" || phase === "live") && ringing?.role === role;
  const incoming =
    phase !== "choosing" && !busyWithSame && ringing && !dismissed.includes(ringing.id) ? ringing : undefined;
  const room = useRef<Room | null>(null);
  const audio = useRef<HTMLDivElement>(null);
  const label = roles.find((item) => item.id === role)?.label ?? role;

  // A spoken answer can move the review on, so keep the page current during a call.
  useEffect(() => {
    if (phase !== "live") return;
    const timer = setInterval(() => {
      for (const key of ["messages", "interview", "events", "session"]) {
        client.invalidateQueries({ queryKey: [key] });
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [phase, client]);

  // Leaving the page ends the call.
  useEffect(() => () => void room.current?.disconnect(), []);

  function reset() {
    room.current = null;
    audio.current?.replaceChildren();
    setJoined(false);
    setAgentState("");
    setMuted(false);
    client.invalidateQueries({ queryKey: ["messages", sessionId] });
  }

  async function call(next: AgentRole) {
    setRole(next);
    setError("");
    setPhase("connecting");
    const current = new Room();
    room.current = current;
    current
      .on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind === Track.Kind.Audio) audio.current?.append(track.attach());
      })
      .on(RoomEvent.ParticipantConnected, () => setJoined(true))
      .on(RoomEvent.ParticipantAttributesChanged, (changed, participant) => {
        if (participant !== current.localParticipant && changed["lk.agent.state"]) {
          setAgentState(changed["lk.agent.state"]);
        }
      })
      .on(RoomEvent.Disconnected, () => {
        if (room.current !== current) return;
        reset();
        setPhase("closed");
      });
    try {
      const { url, token } = await api.createVoiceToken(sessionId, next);
      if (room.current !== current) return;
      await current.connect(url, token);
      await current.localParticipant.setMicrophoneEnabled(true);
      await current.startAudio();
      if (room.current !== current) return void current.disconnect();
      setJoined(current.remoteParticipants.size > 0);
      const agent = [...current.remoteParticipants.values()][0];
      if (agent?.attributes["lk.agent.state"]) setAgentState(agent.attributes["lk.agent.state"]);
      setPhase("live");
    } catch (cause) {
      if (room.current !== current) return;
      reset();
      void current.disconnect();
      setError(cause instanceof Error ? cause.message : "The call could not start.");
      setPhase("choosing");
    }
  }

  function hangUp() {
    const current = room.current;
    reset();
    void current?.disconnect();
    setPhase("closed");
  }

  async function toggleMute() {
    await room.current?.localParticipant.setMicrophoneEnabled(muted);
    setMuted(!muted);
  }

  return (
    <div className="call">
      <div ref={audio} hidden />
      {phase === "choosing" && (
        <div className="call-card stack-sm">
          <strong>Who do you want to call?</strong>
          {roles.map((item) => (
            <Button key={item.id} variant={item.id === suggested ? "primary" : undefined} onClick={() => call(item.id)}>
              {item.label}
            </Button>
          ))}
          {error && <p role="alert">{error}</p>}
          <Button onClick={() => setPhase("closed")}>Cancel</Button>
        </div>
      )}
      {(phase === "connecting" || phase === "live") && !incoming && (
        <div className="call-card stack-sm">
          <strong>{label}</strong>
          <p role="status">
            {phase === "connecting"
              ? "Connecting…"
              : !joined
                ? "Waiting for the agent to join…"
                : muted && agentState === "listening"
                  ? "You're muted. Press Unmute to answer."
                  : (AGENT_STATUS[agentState] ?? "Getting ready. Don't speak yet.")}
          </p>
          <div className="action-row">
            {phase === "live" && <Button onClick={toggleMute}>{muted ? "Unmute" : "Mute"}</Button>}
            <Button variant="primary" onClick={hangUp}>
              Hang up
            </Button>
          </div>
        </div>
      )}
      {incoming && (
        <div className="call-card call-ringing stack-sm" role="alertdialog" aria-label="Incoming call">
          <strong>📞 {roles.find((item) => item.id === incoming.role)?.label} is calling…</strong>
          <div className="action-row">
            <Button
              variant="primary"
              onClick={() => {
                setDismissed((ids) => [...ids, incoming.id]);
                if (room.current) hangUp();
                call(incoming.role);
              }}
            >
              Answer
            </Button>
            <Button onClick={() => setDismissed((ids) => [...ids, incoming.id])}>Decline</Button>
          </div>
        </div>
      )}
      {phase === "closed" && !incoming && (
        <Button variant="primary" onClick={() => setPhase("choosing")}>
          📞 Voice call
        </Button>
      )}
    </div>
  );
}
