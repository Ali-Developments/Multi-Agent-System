import argparse
import gc
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import psutil
import soundfile as sf

MODEL_DIR = Path(__file__).resolve().parent
WEIGHTS_DIR = Path(os.getenv("TTS_MODEL_PATH", str(MODEL_DIR / "weights"))).resolve()
LOG_FILE = MODEL_DIR / "inference.log"

_MODEL = None
_DEVICE = "cpu"
_PROMPT_CACHE: Dict[str, Any] = {}


def _log(msg: str) -> None:
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def load_model() -> None:
    global _MODEL, _DEVICE
    if _MODEL is not None:
        return
    import torch
    from omnivoice import OmniVoice

    _DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    _log(f"Loading VoiceTut Egyptian Tashkeel from {WEIGHTS_DIR} on {_DEVICE} ({dtype})")
    _MODEL = OmniVoice.from_pretrained(str(WEIGHTS_DIR), device_map=_DEVICE, dtype=dtype)
    if hasattr(_MODEL, "eval"):
        _MODEL.eval()


def unload_model() -> None:
    global _MODEL
    if _MODEL is not None:
        del _MODEL
        _MODEL = None
    _PROMPT_CACHE.clear()
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def _resolve_voice(voice_name: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    refs_root = WEIGHTS_DIR / "reference_speakers"
    ref_json = refs_root / "references.json"
    if not ref_json.exists():
        return None, None
    items = json.loads(ref_json.read_text(encoding="utf-8"))
    if not items:
        return None, None
    chosen = items[0]
    if voice_name:
        for it in items:
            stem = Path(it.get("audio_path", "")).stem
            if voice_name.lower() in (
                it.get("speaker_name", "").lower(),
                it.get("name", "").lower(),
                stem.lower(),
                stem.replace("_clean", "").lower(),
            ):
                chosen = it
                break
    audio_path = str(WEIGHTS_DIR / chosen["audio_path"])
    return audio_path, chosen.get("reference_text")


def generate_speech(
    text: str,
    output_path: str,
    voice: Optional[str] = None,
    ref_audio: Optional[str] = None,
    ref_text: Optional[str] = None,
    speed: float = 1.0,
    language: Optional[str] = None,
    num_step: int = 32,
    guidance_scale: float = 2.0,
) -> Dict[str, Any]:
    import torch
    from omnivoice.models.omnivoice import OmniVoiceGenerationConfig

    load_model()
    assert _MODEL is not None

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()

    use_ref_audio = ref_audio
    use_ref_text = ref_text
    if not use_ref_audio:
        use_ref_audio, use_ref_text = _resolve_voice(voice)

    t0 = time.perf_counter()
    gen_cfg = OmniVoiceGenerationConfig(num_step=int(num_step), guidance_scale=float(guidance_scale))
    kwargs: Dict[str, Any] = {
        "text": text,
        "language": language or "arz",
        "generation_config": gen_cfg,
    }

    if use_ref_audio and hasattr(_MODEL, "create_voice_clone_prompt"):
        cache_key = f"{use_ref_audio}||{use_ref_text or ''}"
        if cache_key not in _PROMPT_CACHE:
            with torch.inference_mode():
                _PROMPT_CACHE[cache_key] = _MODEL.create_voice_clone_prompt(
                    ref_audio=use_ref_audio,
                    ref_text=use_ref_text,
                )
        kwargs["voice_clone_prompt"] = _PROMPT_CACHE[cache_key]
    else:
        if use_ref_audio:
            kwargs["ref_audio"] = use_ref_audio
        if use_ref_text:
            kwargs["ref_text"] = use_ref_text

    if speed != 1.0:
        kwargs["speed"] = speed

    with torch.inference_mode():
        audios = _MODEL.generate(**kwargs)
    audio = audios[0]
    if hasattr(audio, "detach"):
        audio = audio.detach().cpu().numpy()
    if audio.ndim > 1:
        audio = audio.squeeze()

    infer_time = round(time.perf_counter() - t0, 3)
    sr = 24000
    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_p), audio, sr)

    duration = round(len(audio) / sr, 3)
    rtf = round(infer_time / duration, 3) if duration > 0 else None
    peak_vram_mb = (
        round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1)
        if torch.cuda.is_available()
        else None
    )

    return {
        "ok": True,
        "audio_path": str(out_p),
        "sample_rate": sr,
        "audio_duration_s": duration,
        "inference_time_s": infer_time,
        "rtf": rtf,
        "peak_vram_mb": peak_vram_mb,
        "cpu_pct": psutil.cpu_percent(interval=None),
    }


def worker_loop() -> None:
    real_stdout = sys.stdout
    sys.stdout = sys.stderr
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req_id = None
        try:
            cmd = json.loads(line)
            req_id = cmd.get("req_id")
            action = cmd.get("cmd")
            if action == "load":
                load_model()
                real_stdout.write("__JSON__:" + json.dumps({"ok": True, "req_id": req_id}) + "\n")
                real_stdout.flush()
            elif action == "unload":
                unload_model()
                real_stdout.write("__JSON__:" + json.dumps({"ok": True, "req_id": req_id}) + "\n")
                real_stdout.flush()
            elif action == "generate":
                res = generate_speech(
                    text=cmd["text"],
                    output_path=cmd["output_path"],
                    voice=cmd.get("voice"),
                    ref_audio=cmd.get("ref_audio"),
                    ref_text=cmd.get("ref_text"),
                    speed=cmd.get("speed", 1.0),
                    language=cmd.get("language"),
                    num_step=cmd.get("num_step", 32),
                    guidance_scale=cmd.get("guidance_scale", 2.0),
                )
                res["req_id"] = req_id
                real_stdout.write("__JSON__:" + json.dumps(res, ensure_ascii=False) + "\n")
                real_stdout.flush()
            else:
                real_stdout.write("__JSON__:" + json.dumps({"ok": False, "req_id": req_id, "error": f"Unknown cmd: {action}"}) + "\n")
                real_stdout.flush()
        except Exception as e:
            _log(f"Worker error: {e}")
            real_stdout.write("__JSON__:" + json.dumps({"ok": False, "req_id": req_id, "error": str(e)}) + "\n")
            real_stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description="VoiceTut Egyptian Tashkeel Inference")
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--text", type=str)
    parser.add_argument("--output", type=str, default=str(MODEL_DIR / "outputs" / "cli_out.wav"))
    parser.add_argument("--voice", type=str, default=None)
    parser.add_argument("--num-step", type=int, default=32)
    args = parser.parse_args()

    if args.worker:
        worker_loop()
    elif args.text:
        res = generate_speech(text=args.text, output_path=args.output, voice=args.voice, num_step=args.num_step)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

