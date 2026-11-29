"""Public facade. Audio dependencies are imported only inside the voice process."""
import os
from voice.conversation_bridge import ConversationBridge
from voice.profiles import PROFILES


class VoiceEngine:
    def __init__(self, bridge):
        self.bridge = bridge
        self.worker = None

    @classmethod
    def from_environment(cls):
        return cls(ConversationBridge(os.environ.get("VOICE_BACKEND_URL", "http://127.0.0.1:8000"),
                                      os.environ["VOICE_USER_TOKEN"], os.environ["VOICE_SESSION_ID"],
                                      os.environ["VOICE_CONVERSATION_ID"], os.environ.get("VOICE_ROLE", "senior")))

    def components(self, tracker):
        from voice_agent.tts_worker import VoiceTutWorkerClient
        from voice_agent.stt_adapter import EgyptianWhisperSTT
        from voice_agent.tts_adapter import create_streaming_voicetut_tts
        from voice_agent.config import TTS_SPEAKER, TTS_NUM_STEPS, TTS_GUIDANCE_SCALE
        profile = PROFILES[self.bridge.role]
        if (TTS_SPEAKER, TTS_NUM_STEPS, TTS_GUIDANCE_SCALE) != ("Abdelrahman", 32, 2.0):
            raise RuntimeError("Voice configuration differs from the approved profile")
        if self.worker is None:
            self.worker = VoiceTutWorkerClient(speaker=profile["speaker"], num_step=profile["num_step"])
            self.worker.start_and_load()
        _, tts = create_streaming_voicetut_tts(self.worker, tracker)
        return EgyptianWhisperSTT(), tts

    async def respond(self, transcript):
        async for text in self.bridge.respond(transcript):
            yield text

    def close(self):
        if self.worker:
            self.worker.close()
