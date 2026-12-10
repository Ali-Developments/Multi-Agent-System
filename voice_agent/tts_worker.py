import json
import logging
import os
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

from voice_agent.config import (
    TTS_GUIDANCE_SCALE,
    TTS_NUM_STEPS,
    TTS_REMOTE_API_KEY,
    TTS_REMOTE_TIMEOUT,
    TTS_REMOTE_URL,
    TTS_SPEAKER,
    VOICETUT_DIR,
    VOICETUT_PYTHON,
    VOICETUT_SCRIPT,
)

logger = logging.getLogger("egyptian-voice-agent.tts-worker")


class VoiceTutWorkerClient:
    """
    VoiceTut TTS client supporting either:
    1. Persistent local IPC to models/voicetut_egyptian_tashkeel/inference.py --worker.
    2. Remote GPU HTTPS endpoint (e.g. Modal VoiceTut service) when TTS_REMOTE_URL is set.
    """

    def __init__(
        self,
        speaker: str = TTS_SPEAKER,
        num_step: int = TTS_NUM_STEPS,
        guidance_scale: float = TTS_GUIDANCE_SCALE,
        remote_url: Optional[str] = None,
        remote_api_key: Optional[str] = None,
        remote_timeout: Optional[float] = None,
    ) -> None:
        self.speaker = speaker
        self.num_step = num_step
        self.guidance_scale = guidance_scale
        self.remote_url = (TTS_REMOTE_URL if remote_url is None else remote_url).strip()
        self.remote_api_key = (TTS_REMOTE_API_KEY if remote_api_key is None else remote_api_key).strip()
        self.remote_timeout = TTS_REMOTE_TIMEOUT if remote_timeout is None else remote_timeout
        self._proc: Optional[subprocess.Popen] = None
        self._http_client: Optional[httpx.Client] = None
        self._thread_lock = threading.Lock()
        self._loaded = False
        self.cold_load_time_s: Optional[float] = None
        self._stderr_tail: list[str] = []

    def _drain_stderr(self, proc: subprocess.Popen) -> None:
        if proc.stderr is None:
            return
        for line in proc.stderr:
            s = line.strip()
            if s:
                self._stderr_tail.append(s)
                if len(self._stderr_tail) > 30:
                    self._stderr_tail.pop(0)

    def _ensure_remote_client(self) -> httpx.Client:
        if self._http_client is None:
            self._http_client = httpx.Client(timeout=self.remote_timeout)
        return self._http_client

    def start_and_load(self) -> float:
        with self._thread_lock:
            if self.remote_url:
                self._ensure_remote_client()
                self._loaded = True
                logger.info(
                    "VoiceTut remote TTS configured (url=%s, speaker=%s, num_step=%d)",
                    self.remote_url,
                    self.speaker,
                    self.num_step,
                )
                return 0.0
            if self._proc is not None and self._proc.poll() is None and self._loaded:
                return 0.0
            if not VOICETUT_PYTHON.exists():
                raise RuntimeError(f"OmniVoice python not found: {VOICETUT_PYTHON}")
            if not VOICETUT_SCRIPT.exists():
                raise RuntimeError(f"VoiceTut inference.py not found: {VOICETUT_SCRIPT}")

            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            self._stderr_tail.clear()

            t0 = time.perf_counter()
            self._proc = subprocess.Popen(
                [str(VOICETUT_PYTHON), str(VOICETUT_SCRIPT), "--worker"],
                cwd=str(VOICETUT_DIR),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                env=env,
            )
            threading.Thread(target=self._drain_stderr, args=(self._proc,), daemon=True).start()

            resp = self._send_cmd({"cmd": "load", "req_id": uuid.uuid4().hex[:8]})
            if not resp.get("ok"):
                raise RuntimeError(f"VoiceTut load failed: {resp.get('error')}")
            load_s = round(time.perf_counter() - t0, 3)
            self.cold_load_time_s = load_s
            self._loaded = True
            logger.info(
                "VoiceTut Egyptian Tashkeel ready in %.3fs (speaker=%s, num_step=%d)",
                load_s,
                self.speaker,
                self.num_step,
            )
            return load_s

    def _send_cmd(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if self._proc is None or self._proc.poll() is not None:
            raise RuntimeError("VoiceTut worker process is not running")
        assert self._proc.stdin is not None and self._proc.stdout is not None
        req_id = payload.get("req_id")
        self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()

        while True:
            line = self._proc.stdout.readline()
            if not line:
                err_ctx = " | ".join(self._stderr_tail[-5:])
                raise RuntimeError(f"VoiceTut worker exited unexpectedly: {err_ctx}")
            s = line.strip()
            data = None
            if s.startswith("__JSON__:"):
                data = json.loads(s[len("__JSON__:"):])
            elif s.startswith("{") and s.endswith("}"):
                try:
                    data = json.loads(s)
                except json.JSONDecodeError:
                    continue
            if data is not None:
                if req_id and data.get("req_id") and data.get("req_id") != req_id:
                    continue
                return data

    def _synthesize_remote(self, text: str, output_path: Path) -> Dict[str, Any]:
        with self._thread_lock:
            is_cold = not self._loaded
            cold_s = self.start_and_load() if is_cold else 0.0
            client = self._ensure_remote_client()
            t0 = time.perf_counter()
            headers = {"Content-Type": "application/json"}
            if self.remote_api_key:
                headers["Authorization"] = f"Bearer {self.remote_api_key}"
            resp = client.post(
                self.remote_url,
                json={
                    "text": text,
                    "voice": self.speaker,
                    "language": "arz",
                    "num_step": self.num_step,
                    "guidance_scale": self.guidance_scale,
                },
                headers=headers,
            )
            if resp.status_code != 200:
                detail = resp.text[:300]
                raise RuntimeError(f"Remote VoiceTut TTS failed ({resp.status_code}): {detail}")
            audio_bytes = resp.content
            if len(audio_bytes) < 12 or audio_bytes[:4] != b"RIFF":
                raise RuntimeError("Remote VoiceTut TTS did not return valid WAV audio")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(audio_bytes)
            infer_hdr = resp.headers.get("x-inference-time-s", "").strip()
            dur_hdr = resp.headers.get("x-audio-duration-s", "").strip()
            return {
                "ok": True,
                "audio_path": str(output_path),
                "sample_rate": int(resp.headers.get("x-sample-rate") or 24000),
                "inference_time_s": float(infer_hdr) if infer_hdr else None,
                "audio_duration_s": float(dur_hdr) if dur_hdr else None,
                "is_cold_start": is_cold,
                "cold_load_time_s": cold_s,
                "wall_time_s": round(time.perf_counter() - t0, 3),
            }

    def synthesize_to_wav(self, text: str, output_path: Path) -> Dict[str, Any]:
        if self.remote_url:
            return self._synthesize_remote(text, output_path)
        is_cold = not (self._proc is not None and self._proc.poll() is None and self._loaded)
        cold_s = self.start_and_load() if is_cold else 0.0
        with self._thread_lock:
            t0 = time.perf_counter()
            req_id = uuid.uuid4().hex[:10]
            try:
                resp = self._send_cmd({
                    "cmd": "generate",
                    "req_id": req_id,
                    "text": text,
                    "output_path": str(output_path),
                    "voice": self.speaker,
                    "language": "arz",
                    "num_step": self.num_step,
                    "guidance_scale": self.guidance_scale,
                })
            except RuntimeError:
                # Crash recovery: restart worker once if process died
                logger.warning("VoiceTut worker crashed; restarting once...")
                self._loaded = False
                self._proc = None
                cold_s = self.start_and_load()
                is_cold = True
                resp = self._send_cmd({
                    "cmd": "generate",
                    "req_id": req_id,
                    "text": text,
                    "output_path": str(output_path),
                    "voice": self.speaker,
                    "language": "arz",
                    "num_step": self.num_step,
                    "guidance_scale": self.guidance_scale,
                })
            if not resp.get("ok"):
                raise RuntimeError(f"VoiceTut synthesis failed: {resp.get('error')}")
            resp["is_cold_start"] = is_cold
            resp["cold_load_time_s"] = cold_s
            resp["wall_time_s"] = round(time.perf_counter() - t0, 3)
            return resp

    def close(self) -> None:
        with self._thread_lock:
            if self._http_client is not None:
                try:
                    self._http_client.close()
                except Exception:
                    pass
                self._http_client = None
            if self._proc is not None:
                try:
                    if self._proc.poll() is None and self._proc.stdin:
                        self._proc.stdin.write(json.dumps({"cmd": "unload"}) + "\n")
                        self._proc.stdin.flush()
                        self._proc.wait(timeout=3)
                except Exception:
                    pass
                try:
                    if self._proc.poll() is None:
                        self._proc.terminate()
                        self._proc.wait(timeout=3)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass
                self._proc = None
                self._loaded = False

