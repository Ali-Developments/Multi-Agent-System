"""Public facade. Audio dependencies are imported only inside the voice process."""
import os
import re
from uuid import UUID, uuid5
from voice.conversation_bridge import ConversationBridge
from voice.profiles import PROFILES

DYNAMIC_ROOM_RE = re.compile(
    r"^workplace-([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})(?:-(client|pm|senior|qa))?$"
)
VOICE_NAMESPACE = UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")

_SHARED_TTS_WORKER = None


def parse_workplace_room(room_name: str, default_role: str = "senior") -> tuple[str, str, str]:
    """Parse room name `workplace-<session_uuid>[-<role>]` into `(session_id, role, conversation_id)`."""
    match = DYNAMIC_ROOM_RE.fullmatch((room_name or "").strip())
    if not match:
        raise PermissionError("Room name is not an authorized workplace voice room")
    session_id = str(UUID(match.group(1)))
    role = match.group(2) or default_role
    if role not in PROFILES:
        raise ValueError("Unsupported voice role")
    conversation_id = str(uuid5(VOICE_NAMESPACE, f"voice:{session_id}:{role}"))
    return session_id, role, conversation_id


class VoiceEngine:
    def __init__(self, bridge, *, shared_worker=True):
        self.bridge = bridge
        self.worker = None
        self.shared_worker = shared_worker

    @classmethod
    def from_environment(cls):
        return cls(
            ConversationBridge(
                os.environ.get("VOICE_BACKEND_URL", "http://127.0.0.1:8000"),
                os.environ["VOICE_USER_TOKEN"],
                os.environ["VOICE_SESSION_ID"],
                os.environ["VOICE_CONVERSATION_ID"],
                os.environ.get("VOICE_ROLE", "senior"),
            )
        )

    @classmethod
    def for_room(cls, room_name: str):
        base_url = os.environ.get("VOICE_BACKEND_URL", "http://127.0.0.1:8000")
        pinned_session = os.environ.get("VOICE_SESSION_ID", "").strip()
        default_role = os.environ.get("VOICE_ROLE", "senior").strip() or "senior"
        session_id, role, conversation_id = parse_workplace_room(room_name, default_role)
        if pinned_session and session_id != pinned_session:
            raise PermissionError("Voice worker is bound to a different session")
        user_token = os.environ.get("VOICE_USER_TOKEN", "").strip()
        livekit_secret = os.environ.get("LIVEKIT_API_SECRET", "").strip()
        if livekit_secret:
            bridge = ConversationBridge.for_worker_secret(
                base_url,
                livekit_secret,
                session_id,
                os.environ.get("VOICE_CONVERSATION_ID", "").strip() or conversation_id,
                role,
            )
        elif user_token:
            bridge = ConversationBridge(
                base_url,
                user_token,
                session_id,
                os.environ.get("VOICE_CONVERSATION_ID", "").strip() or conversation_id,
                role,
            )
        else:
            raise RuntimeError("LIVEKIT_API_SECRET or VOICE_USER_TOKEN is required for VoiceEngine")
        return cls(bridge, shared_worker=True)

    def components(self, tracker):
        global _SHARED_TTS_WORKER
        from voice_agent.tts_worker import VoiceTutWorkerClient
        from voice_agent.stt_adapter import EgyptianWhisperSTT
        from voice_agent.tts_adapter import create_streaming_voicetut_tts
        from voice_agent.config import TTS_NUM_STEPS, TTS_GUIDANCE_SCALE

        profile = PROFILES[self.bridge.role]
        if (TTS_NUM_STEPS, TTS_GUIDANCE_SCALE) != (32, 2.0):
            raise RuntimeError("Voice configuration differs from the approved profile")
        if self.shared_worker:
            if _SHARED_TTS_WORKER is None:
                _SHARED_TTS_WORKER = VoiceTutWorkerClient(
                    speaker=profile["speaker"], num_step=profile["num_step"]
                )
                _SHARED_TTS_WORKER.start_and_load()
            # The model is shared; the voice is chosen per call.
            _SHARED_TTS_WORKER.speaker = profile["speaker"]
            self.worker = _SHARED_TTS_WORKER
        elif self.worker is None:
            self.worker = VoiceTutWorkerClient(
                speaker=profile["speaker"], num_step=profile["num_step"]
            )
            self.worker.start_and_load()
        _, tts = create_streaming_voicetut_tts(self.worker, tracker)
        return EgyptianWhisperSTT(), tts

    async def respond(self, transcript):
        async for text in self.bridge.respond(transcript):
            yield text

    def close(self):
        if self.worker and not self.shared_worker:
            self.worker.close()
