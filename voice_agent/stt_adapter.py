import asyncio
import io
import logging
import os
import time
from typing import Any, Optional

import numpy as np
import soundfile as sf
from livekit import rtc
from livekit.agents import APIConnectOptions, DEFAULT_API_CONNECT_OPTIONS, NOT_GIVEN, NotGivenOr, stt
from livekit.agents.utils import AudioBuffer

from voice_agent.config import GROQ_STT_MODEL, STT_PROVIDER
from voice_agent.telemetry import log_metrics

logger = logging.getLogger("egyptian-voice-agent.stt")


class EgyptianWhisperSTT(stt.STT):
    """
    Production Groq Whisper STT with 16 kHz mono PCM16 WAV upload.
    Note: Microphone audio is sent to Groq's Whisper API.
    """

    def __init__(self) -> None:
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))
        self._stt_provider = STT_PROVIDER
        self._async_lock = asyncio.Lock()
        self.on_turn_transcribed: Optional[Any] = None
        self.groq_model = GROQ_STT_MODEL
        self._groq_client = None
        if os.getenv("GROQ_API_KEY"):
            from groq import Groq

            self._groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
            logger.info("Using Groq STT: %s (microphone audio sent to Groq API)", self.groq_model)

    def transcribe_array(self, audio_f32: np.ndarray, sample_rate: int) -> tuple[str, float]:
        if len(audio_f32) < int(0.4 * sample_rate):
            return "", 0.0
        rms = float(np.sqrt(np.mean(np.square(audio_f32))))
        if rms < 0.005:
            return "", 0.0
        if self._groq_client is None:
            raise RuntimeError("GROQ_API_KEY is required for Groq Whisper STT")

        t0 = time.perf_counter()
        if sample_rate != 16000:
            x_old = np.linspace(0.0, 1.0, len(audio_f32), endpoint=False)
            audio_f32 = np.interp(
                np.linspace(0.0, 1.0, int(len(audio_f32) * 16000 / sample_rate), endpoint=False),
                x_old,
                audio_f32,
            ).astype(np.float32)

        buf = io.BytesIO()
        pcm16 = (np.clip(audio_f32, -1.0, 1.0) * 32767.0).astype(np.int16)
        sf.write(buf, pcm16, 16000, format="WAV", subtype="PCM_16")
        buf.seek(0)
        resp = self._groq_client.audio.transcriptions.create(
            file=("utterance.wav", buf.read()),
            model=self.groq_model,
            language="ar",
            prompt="كلام باللهجة المصرية العامية مع كلمات إنجليزية مثل meeting و team و presentation.",
            response_format="json",
        )
        text = resp.text.strip()
        latency = round(time.perf_counter() - t0, 3)

        hallucinations = ("اشتركوا في القناة", "لا تنسوا الاشتراك", "شكراً للمشاهدة", "شكرا للمشاهدة")
        if any(h in text for h in hallucinations) and len(text) < 40:
            text = ""
        return text, latency

    async def _recognize_impl(
        self,
        buffer: AudioBuffer,
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
    ) -> stt.SpeechEvent:
        frame = rtc.combine_audio_frames(buffer)
        pcm = np.frombuffer(frame.data, dtype=np.int16)
        if frame.num_channels > 1:
            pcm = pcm.reshape(-1, frame.num_channels).mean(axis=1)
        audio_f32 = pcm.astype(np.float32) / 32768.0

        try:
            async with self._async_lock:
                text, latency = await asyncio.to_thread(
                    self.transcribe_array, audio_f32, frame.sample_rate
                )
            if self.on_turn_transcribed:
                self.on_turn_transcribed(text, latency)
            logger.info("STT (%s) [%.3fs]: %s", self._stt_provider, latency, text)
            return stt.SpeechEvent(
                type=stt.SpeechEventType.FINAL_TRANSCRIPT,
                alternatives=[stt.SpeechData(language="ar", text=text)],
            )
        except Exception as e:
            logger.error("STT error: %s", e)
            log_metrics({"event": "stt_error", "error": str(e)})
            raise

