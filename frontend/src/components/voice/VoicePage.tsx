import { useEffect, useRef, useState } from "react";
import {
  Room,
  RoomEvent,
  Track,
  ConnectionState,
  type TranscriptionSegment,
} from "livekit-client";
import { Mic, MicOff, Phone, PhoneOff, Volume2 } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useWorkspace } from "../../context/WorkspaceContext";
import { api } from "../../lib/api";
import { AGENT_DIRECTORY, AGENT_ROLES } from "../../design-system/tokens";
import { Heading, EmptySession, ErrorNotice, Badge, human } from "../shared/UI";
import { AgentAvatar } from "../shared/AgentAvatar";
import type { AgentRole } from "../../types/api";

export default function VoicePage() {
  const { activeSession, activeSessionId, activeRole, setActiveRole, token } = useWorkspace();
  const room = useRef<Room | null>(null);
  const audio = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<ConnectionState>(ConnectionState.Disconnected);
  const [joining, setJoining] = useState(false);
  const [muted, setMuted] = useState(true);
  const [speakers, setSpeakers] = useState<string[]>([]);
  const [participants, setParticipants] = useState(0);
  const [level, setLevel] = useState(0);
  const [error, setError] = useState<unknown>();
  const [playback, setPlayback] = useState(true);
  const [transcripts, setTranscripts] = useState<Record<string, TranscriptionSegment>>({});
  const [binding, setBinding] = useState("");
  const [roomName, setRoomName] = useState("");
  const connected = state === ConnectionState.Connected;

  const history = useQuery({
    queryKey: ["voiceHistory", activeSessionId, activeRole, token],
    enabled: Boolean(activeSessionId),
    queryFn: () => api.listSessionMessages(activeSessionId, activeRole),
    refetchInterval: connected ? 4000 : false,
  });

  useEffect(
    () => () => {
      void room.current?.disconnect();
      room.current = null;
    },
    []
  );

  useEffect(() => {
    if (!connected) {
      setLevel(0);
      return;
    }
    const timer = window.setInterval(() => {
      const r = room.current;
      setLevel(
        Math.max(
          r?.localParticipant.audioLevel || 0,
          ...Array.from(r?.remoteParticipants.values() || []).map((p) => p.audioLevel)
        )
      );
    }, 100);
    return () => clearInterval(timer);
  }, [connected]);

  if (!activeSessionId) return <EmptySession />;

  async function leave() {
    await room.current?.disconnect();
    room.current = null;
    setState(ConnectionState.Disconnected);
    setMuted(true);
    setParticipants(0);
    setSpeakers([]);
    setRoomName("");
    if (audio.current) audio.current.replaceChildren();
  }

  async function selectRole(nextRole: AgentRole) {
    if (joining) return;
    if (connected) {
      await leave();
    }
    setActiveRole(nextRole);
    setError(null);
    setTranscripts({});
  }

  async function join() {
    setJoining(true);
    setError(null);
    setTranscripts({});
    const current = new Room({ adaptiveStream: true });
    room.current = current;
    current.on(RoomEvent.ConnectionStateChanged, setState);
    const count = () => setParticipants(current.remoteParticipants.size);
    current
      .on(RoomEvent.ParticipantConnected, count)
      .on(RoomEvent.ParticipantDisconnected, count);
    current.on(RoomEvent.ActiveSpeakersChanged, (items) =>
      setSpeakers(items.map((p) => p.identity))
    );
    current.on(RoomEvent.AudioPlaybackStatusChanged, () =>
      setPlayback(current.canPlaybackAudio)
    );
    current.on(RoomEvent.TrackSubscribed, (track) => {
      if (track.kind === Track.Kind.Audio) audio.current?.appendChild(track.attach());
    });
    current.on(RoomEvent.TrackUnsubscribed, (track) =>
      track.detach().forEach((el) => el.remove())
    );
    current.on(RoomEvent.TranscriptionReceived, (items) =>
      setTranscripts((prev) => {
        const next = { ...prev };
        items.forEach((s) => {
          next[s.id] = s;
        });
        return next;
      })
    );
    try {
      const credentials = await api.createVoiceToken(activeSessionId, activeRole);
      setBinding(credentials.role_selection);
      setRoomName(credentials.room);
      await current.connect(credentials.url, credentials.token);
      count();
      await current.startAudio();
      setPlayback(current.canPlaybackAudio);
    } catch (e) {
      setError(e);
      await current.disconnect();
    } finally {
      setJoining(false);
    }
  }

  async function toggleMic() {
    try {
      await room.current?.localParticipant.setMicrophoneEnabled(muted);
      setMuted(!muted);
    } catch (e) {
      setError(e);
    }
  }

  const agent = AGENT_DIRECTORY[activeRole];

  return (
    <div className="page-stack">
      <Heading
        eyebrow="VOICE MEETING ROOM"
        title="Talk it through in Egyptian Arabic."
      >
        Select any AI coworker below to open a dedicated LiveKit voice room backed by Whisper STT and the shared VoiceTut Egyptian Tashkeel GPU engine (Abdelrahman · 32 steps).
      </Heading>

      <div className="role-tabs" aria-label="Select coworker for voice meeting">
        {AGENT_ROLES.map((role) => (
          <button
            type="button"
            disabled={joining}
            key={role}
            aria-pressed={activeRole === role}
            onClick={() => void selectRole(role)}
          >
            <AgentAvatar role={role} />
            <span>
              <strong>{AGENT_DIRECTORY[role].name}</strong>
              <small>{AGENT_DIRECTORY[role].jobTitle}</small>
            </span>
          </button>
        ))}
      </div>

      <div className="voice-layout">
        <section className="panel voice-room">
          <div className="section-title">
            <div>
              <h2>{agent.name} · {agent.jobTitle}</h2>
              <p className="muted text-xs mt-1">
                {activeSession?.tasks?.[0]?.title || activeSession?.scenario?.title || "Active session"}
              </p>
            </div>
            <Badge>{joining ? "Connecting…" : state}</Badge>
          </div>

          <div className="voice-center">
            <AgentAvatar
              role={activeRole}
              size="lg"
              isSpeaking={speakers.some(
                (id) => id !== room.current?.localParticipant.identity
              )}
            />
            <h3>{agent.arabicTitle}</h3>
            <p className="muted">
              {participants
                ? `${participants} remote participant${participants === 1 ? "" : "s"} connected in ${roomName}`
                : connected
                ? `Connected to ${roomName} · waiting for the voice worker`
                : `Ready to join workplace-${activeSessionId.slice(0, 8)}…-${activeRole}`}
            </p>
            <div
              className="audio-meter"
              role="meter"
              aria-label="Live audio activity"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(level * 100)}
            >
              <span style={{ width: `${Math.min(level * 100, 100)}%` }} />
            </div>
            <p className="muted text-sm">
              {speakers.length
                ? "Live speech activity detected"
                : "No speech activity detected"}
            </p>
          </div>

          <ErrorNotice error={error} />
          {!playback && (
            <button
              type="button"
              className="button"
              onClick={() => void room.current?.startAudio().catch(setError)}
            >
              <Volume2 size={16} aria-hidden="true" /> Enable audio playback
            </button>
          )}

          <div className="voice-controls">
            {connected ? (
              <>
                <button
                  type="button"
                  className="button"
                  onClick={toggleMic}
                  aria-pressed={!muted}
                >
                  {muted ? (
                    <MicOff size={18} aria-hidden="true" />
                  ) : (
                    <Mic size={18} aria-hidden="true" />
                  )}{" "}
                  {muted ? "Enable microphone" : "Mute microphone"}
                </button>
                <button type="button" className="button danger" onClick={leave}>
                  <PhoneOff size={18} aria-hidden="true" /> Leave room
                </button>
              </>
            ) : (
              <button
                type="button"
                className="button primary"
                disabled={joining}
                onClick={join}
              >
                <Phone size={18} aria-hidden="true" />{" "}
                {joining ? "Connecting…" : `Join ${agent.name}’s voice room`}
              </button>
            )}
          </div>

          <p className="notice">
            Dynamic role routing dispatches room{" "}
            <code className="font-mono text-xs" translate="no">
              {roomName || `workplace-${activeSessionId.slice(0, 8)}…-${activeRole}`}
            </code>{" "}
            to <strong>{agent.name}</strong> ({agent.role.toUpperCase()}) while sharing a single persistent GPU VoiceTut worker.{" "}
            {binding && `Mode: ${binding}.`}
          </p>
          <div ref={audio} />
        </section>

        <section className="panel">
          <div className="section-title">
            <h3>Conversation transcript ({agent.name})</h3>
            <Badge>Live evidence</Badge>
          </div>
          <div className="transcript">
            {Object.values(transcripts).map((t) => (
              <p key={t.id} className={t.final ? "" : "muted"} dir="auto">
                {t.text}
              </p>
            ))}
            {!Object.keys(transcripts).length && (
              <p className="muted">
                Transcripts appear when the voice service publishes speech. No audio is simulated.
              </p>
            )}
          </div>
          <h4 className="mt-6">Saved voice turns ({agent.role})</h4>
          <ErrorNotice error={history.error} />
          {history.data
            ?.filter((m) => m.channel === "voice")
            .map((m) => (
              <article className="finding" key={m.id}>
                <small className="muted">
                  {m.sender} · {m.agent_role} · {human(m.delivery_status)}
                </small>
                <p dir="auto">{m.content}</p>
              </article>
            ))}
        </section>
      </div>
    </div>
  );
}
