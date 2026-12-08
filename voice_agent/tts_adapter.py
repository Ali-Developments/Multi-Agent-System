import asyncio
import logging
import re
import tempfile
import time
import uuid
from pathlib import Path
from typing import Optional

import numpy as np
import psutil
import soundfile as sf
from livekit.agents import APIConnectOptions, DEFAULT_API_CONNECT_OPTIONS, tokenize, tts

from voice_agent.config import TTS_SPEAKER
from voice_agent.telemetry import TurnTracker, log_metrics, log_trace
from voice_agent.tts_worker import VoiceTutWorkerClient

logger = logging.getLogger("egyptian-voice-agent.tts-adapter")

_MARKDOWN_STRIP_RE = re.compile(r"[*_`#]+")
_LIST_PREFIX_RE = re.compile(r"(?m)^\s*(?:[-•]|\d+\.)\s+")


def clean_speakable_text(text: str) -> str:
    s = _LIST_PREFIX_RE.sub("", text or "")
    s = _MARKDOWN_STRIP_RE.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


class ArabicEnglishSentenceTokenizer(tokenize.SentenceTokenizer):
    """
    Single authoritative speakable text buffer for Arabic + English code-switching.
    Splits on '.', '!', '?', '؟', newline, and Arabic comma '،' once buffer >= min_len.
    Flushes any remaining unpunctuated tail on end_input().
    """

    def __init__(self, min_sentence_len: int = 24) -> None:
        super().__init__()
        self._min_len = min_sentence_len

    def tokenize(self, text: str, *, language: str | None = None) -> list[str]:
        parts = re.split(r"(?<=[.!?\u061f\n])\s+", text.strip())
        return [p.strip() for p in parts if p.strip()]

    def stream(self, *, language: str | None = None) -> "ArabicEnglishSentenceStream":
        return ArabicEnglishSentenceStream(min_sentence_len=self._min_len)


class ArabicEnglishSentenceStream(tokenize.SentenceStream):
    def __init__(self, min_sentence_len: int = 24) -> None:
        super().__init__()
        self._min_len = min_sentence_len
        self._buf = ""

    def _emit_ready(self, force: bool = False) -> None:
        while self._buf:
            # Split only on true sentence boundaries (. ! ? ؟ \n) to preserve natural Egyptian prosody
            m = re.search(r"[.!?\u061f\n]", self._buf)
            if m and (m.end() >= self._min_len or force):
                chunk = clean_speakable_text(self._buf[: m.end()])
                self._buf = self._buf[m.end() :].lstrip()
                if chunk:
                    self._event_ch.send_nowait(
                        tokenize.TokenData(token=chunk, segment_id=uuid.uuid4().hex[:8])
                    )
                continue
            break

        if force and self._buf.strip():
            tail = clean_speakable_text(self._buf)
            self._buf = ""
            if tail:
                self._event_ch.send_nowait(
                    tokenize.TokenData(token=tail, segment_id=uuid.uuid4().hex[:8])
                )

    def push_text(self, text: str) -> None:
        self._buf += text
        self._emit_ready(force=False)

    def flush(self) -> None:
        self._emit_ready(force=True)

    def end_input(self) -> None:
        self._emit_ready(force=True)
        self._event_ch.close()

    async def aclose(self) -> None:
        self._event_ch.close()


class VoiceTutTashkeelTTS(tts.TTS):
    def __init__(
        self,
        worker: VoiceTutWorkerClient,
        speaker: str = TTS_SPEAKER,
        tracker: Optional[TurnTracker] = None,
    ) -> None:
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False),
            sample_rate=24000,
            num_channels=1,
        )
        self._worker = worker
        self._speaker = speaker
        self._async_lock = asyncio.Lock()
        self.tracker = tracker

    def synthesize(
        self,
        text: str,
        *,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
    ) -> "VoiceTutChunkedStream":
        gen_id = self.tracker.generation_id if self.tracker else 0
        return VoiceTutChunkedStream(
            tts_engine=self,
            worker=self._worker,
            async_lock=self._async_lock,
            expected_gen_id=gen_id,
            input_text=text,
            conn_options=conn_options,
        )


class VoiceTutChunkedStream(tts.ChunkedStream):
    def __init__(
        self,
        *,
        tts_engine: VoiceTutTashkeelTTS,
        worker: VoiceTutWorkerClient,
        async_lock: asyncio.Lock,
        expected_gen_id: int,
        input_text: str,
        conn_options: APIConnectOptions,
    ) -> None:
        super().__init__(tts=tts_engine, input_text=input_text, conn_options=conn_options)
        self._tts_engine = tts_engine
        self._worker = worker
        self._async_lock = async_lock
        self._expected_gen_id = expected_gen_id

    def _is_stale(self) -> bool:
        t = self._tts_engine.tracker
        return t is not None and t.generation_id != self._expected_gen_id

    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        text = clean_speakable_text(self._input_text)
        if not text or self._is_stale():
            return

        req_id = uuid.uuid4().hex[:10]
        turn_id = self._tts_engine.tracker.turn_id if self._tts_engine.tracker else req_id

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            t_q = time.perf_counter()
            async with self._async_lock:
                if self._is_stale():
                    log_trace({"event": "tts_stale_rejected_before_gpu", "turn_id": turn_id, "text": text})
                    return
                t_gpu = time.perf_counter()
                res = await asyncio.wait_for(
                    asyncio.to_thread(self._worker.synthesize_to_wav, text, tmp_path),
                    timeout=90.0,
                )

            if self._is_stale():
                log_trace({"event": "tts_stale_rejected_after_gpu", "turn_id": turn_id, "text": text})
                return

            audio, sr = sf.read(str(tmp_path), dtype="float32")
            if audio.ndim > 1:
                audio = np.mean(audio, axis=1)
            if sr != 24000:
                x_old = np.linspace(0.0, 1.0, len(audio), endpoint=False)
                audio = np.interp(
                    np.linspace(0.0, 1.0, int(len(audio) * 24000 / sr), endpoint=False),
                    x_old,
                    audio,
                ).astype(np.float32)

            pcm16 = (np.clip(audio, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()
            output_emitter.initialize(
                request_id=req_id,
                sample_rate=24000,
                num_channels=1,
                mime_type="audio/pcm",
                stream=False,
            )
            output_emitter.push(pcm16)
            output_emitter.flush()
            first_audio_ts = time.perf_counter()

            e2e = None
            if self._tts_engine.tracker and "T_vad_end" in self._tts_engine.tracker.marks:
                e2e = round(first_audio_ts - self._tts_engine.tracker.marks["T_vad_end"], 3)

            vm = psutil.virtual_memory()
            log_metrics({
                "event": "tts_turn",
                "turn_id": turn_id,
                "generation_id": self._expected_gen_id,
                "text": text,
                "speaker": self._worker.speaker,
                "num_step": self._worker.num_step,
                "is_cold_start": res.get("is_cold_start"),
                "cold_load_time_s": res.get("cold_load_time_s"),
                "tts_queue_wait_s": round(t_gpu - t_q, 3),
                "tts_inference_s": res.get("inference_time_s"),
                "tts_first_audio_s": round(first_audio_ts - t_q, 3),
                "tts_duration_s": res.get("audio_duration_s"),
                "tts_rtf": res.get("rtf"),
                "user_end_to_first_audio_s": e2e,
                "peak_vram_mb": res.get("peak_vram_mb"),
                "cpu_pct": psutil.cpu_percent(interval=None),
                "ram_used_gb": round(vm.used / (1024 ** 3), 2),
            })
        except asyncio.CancelledError:
            log_trace({"event": "tts_cancelled", "turn_id": turn_id, "text": text})
            raise
        except Exception as e:
            logger.error("TTS synthesis error: %s", e)
            log_metrics({"event": "tts_error", "turn_id": turn_id, "text": text, "error": str(e)})
            raise
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass


def create_streaming_voicetut_tts(
    worker: VoiceTutWorkerClient,
    tracker: Optional[TurnTracker] = None,
) -> tuple[VoiceTutTashkeelTTS, tts.StreamAdapter]:
    base = VoiceTutTashkeelTTS(worker=worker, speaker=worker.speaker, tracker=tracker)
    adapter = tts.StreamAdapter(
        tts=base,
        sentence_tokenizer=ArabicEnglishSentenceTokenizer(min_sentence_len=24),
    )
    return base, adapter

