"""Modal GPU serverless endpoint for VoiceTut Egyptian Tashkeel TTS.

This module is standalone for `modal deploy voice_agent/modal_tts.py`.
It is never imported by the Railway FastAPI backend or background worker.
"""

from __future__ import annotations

import hmac
import os
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Optional

from fastapi import Header, HTTPException, Response
import modal

APP_NAME = "devsim-voicetut-tts"
VOLUME_NAME = "voicetut-egyptian-weights"
WEIGHTS_MOUNT = "/weights"
ALLOWED_SPEAKERS = frozenset({"Omar", "Asmaa", "Abdelrahman", "Yasmin"})

app = modal.App(APP_NAME)
weights_volume = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch==2.6.0",
        "torchaudio==2.6.0",
        index_url="https://download.pytorch.org/whl/cu124",
    )
    .pip_install(
        "omnivoice==0.2.1",
        "voicetut-tts==0.1.1",
        "transformers==5.24.1",
        "huggingface-hub>=0.30.0",
        "soundfile==0.14.0",
        "psutil==7.2.2",
        "fastapi[standard]>=0.115,<1",
    )
    .env({"TTS_MODEL_PATH": WEIGHTS_MOUNT})
    .add_local_file("models/voicetut_egyptian_tashkeel/inference.py", "/app/inference.py")
    .add_local_file("scripts/download_model.py", "/app/download_model.py")
)


def _authorize(authorization: Optional[str], expected_token: str) -> None:
    if not expected_token:
        raise HTTPException(status_code=503, detail="TTS_REMOTE_API_KEY is not configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    provided = authorization[len("Bearer ") :].strip()
    if not hmac.compare_digest(provided, expected_token):
        raise HTTPException(status_code=401, detail="Invalid bearer token")


@app.cls(
    image=image,
    gpu="L4",
    volumes={WEIGHTS_MOUNT: weights_volume},
    scaledown_window=120,
    min_containers=0,
    secrets=[modal.Secret.from_name("voicetut-tts-secrets")],
)
class VoiceTutModalService:
    @modal.enter()
    def startup(self) -> None:
        if "/app" not in sys.path:
            sys.path.insert(0, "/app")
        import download_model
        import inference

        weights_dir = Path(WEIGHTS_MOUNT)
        if not download_model.is_complete(weights_dir):
            download_model.ensure_weights(weights_dir)
            weights_volume.commit()
        inference.load_model()

    @modal.fastapi_endpoint(method="POST", docs=False)
    def synthesize(self, payload: dict, authorization: Optional[str] = Header(default=None)):
        _authorize(authorization, os.getenv("TTS_REMOTE_API_KEY", "").strip())

        text = str(payload.get("text") or "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="Text must not be empty")
        if len(text) > 4000:
            raise HTTPException(status_code=400, detail="Text exceeds 4000 characters")

        voice = str(payload.get("voice") or "Abdelrahman").strip()
        if voice not in ALLOWED_SPEAKERS:
            raise HTTPException(status_code=400, detail="Unsupported speaker profile")

        language = str(payload.get("language") or "arz").strip() or "arz"
        num_step = int(payload.get("num_step", 32))
        guidance_scale = float(payload.get("guidance_scale", 2.0))

        if "/app" not in sys.path:
            sys.path.insert(0, "/app")
        import inference

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            out_path = Path(tmp.name)

        try:
            res = inference.generate_speech(
                text=text,
                output_path=str(out_path),
                voice=voice,
                language=language,
                num_step=num_step,
                guidance_scale=guidance_scale,
            )
            wav_bytes = out_path.read_bytes()
        finally:
            out_path.unlink(missing_ok=True)

        headers = {
            "X-Speaker": voice,
            "X-Inference-Time-S": str(res.get("inference_time_s", "")),
            "X-Audio-Duration-S": str(res.get("audio_duration_s", "")),
            "X-Sample-Rate": str(res.get("sample_rate", 24000)),
            "X-Request-Id": uuid.uuid4().hex[:10],
        }
        return Response(content=wav_bytes, media_type="audio/wav", headers=headers)
