"""
Reproducible model downloader for Arabic-Voice-Agent.
Downloads ONLY the approved production TTS checkpoint:
  - masterofaudio2077/voicetut-egyptian-tashkeel (Apache-2.0)
  - audio_tokenizer & tokenizer from k2-fsa/OmniVoice (Apache-2.0)
  - Reference speakers (one per agent) from niobures/VoiceTut-TTS (Apache-2.0)
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def resolve_weights_dir() -> Path:
    return Path(
        os.getenv("TTS_MODEL_PATH", str(ROOT / "models" / "voicetut_egyptian_tashkeel" / "weights"))
    ).resolve()


WEIGHTS_DIR = resolve_weights_dir()

TASHKEEL_REPO = "masterofaudio2077/voicetut-egyptian-tashkeel"
TASHKEEL_REV = "aea0f6d2df7262a37024cde17e137b48b9fd1c98"

OMNIVOICE_REPO = "k2-fsa/OmniVoice"
OMNIVOICE_REV = "3fc979d1cd72492cd679c5ac2611e0d7ac047ba1"

VOICETUT_REPO = "niobures/VoiceTut-TTS"
VOICETUT_REV = "ffbb7484fe972fbdc8e1fd6bafc8c74577d06746"

REQUIRED_FILES = [
    "config.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
    "audio_tokenizer/config.json",
    "audio_tokenizer/model.safetensors",
    "reference_speakers/references.json",
    *[f"reference_speakers/{name}_clean.wav" for name in ("Abdelrahman", "Omar", "Asmaa", "Yasmin")],
]


def is_complete(weights_dir: Path | None = None) -> bool:
    target = weights_dir or resolve_weights_dir()
    return all((target / rel).exists() and (target / rel).stat().st_size > 0 for rel in REQUIRED_FILES)


def ensure_weights(weights_dir: Path | None = None, *, force: bool = False) -> Path:
    target = (weights_dir or resolve_weights_dir()).resolve()
    target.mkdir(parents=True, exist_ok=True)
    if is_complete(target) and not force:
        print(f"VoiceTut Egyptian Tashkeel weights already installed at {target}")
        return target

    from huggingface_hub import hf_hub_download, snapshot_download

    print(f"[1/3] Downloading {TASHKEEL_REPO}@{TASHKEEL_REV[:8]}...")
    snapshot_download(
        repo_id=TASHKEEL_REPO,
        revision=TASHKEEL_REV,
        local_dir=str(target),
        ignore_patterns=["samples/*", "assets/*"],
    )

    print(f"[2/3] Downloading audio_tokenizer & tokenizer from {OMNIVOICE_REPO}@{OMNIVOICE_REV[:8]}...")
    snapshot_download(
        repo_id=OMNIVOICE_REPO,
        revision=OMNIVOICE_REV,
        local_dir=str(target),
        allow_patterns=["tokenizer.json", "tokenizer_config.json", "audio_tokenizer/*"],
    )

    print(f"[3/3] Downloading the four reference speakers from {VOICETUT_REPO}@{VOICETUT_REV[:8]}...")
    for fname in ["reference_speakers/references.json", *REQUIRED_FILES[-4:]]:
        hf_hub_download(
            repo_id=VOICETUT_REPO,
            filename=fname,
            revision=VOICETUT_REV,
            local_dir=str(target),
        )

    if not is_complete(target):
        missing = [f for f in REQUIRED_FILES if not (target / f).exists()]
        raise RuntimeError(f"Missing required files after download: {missing}")

    print(f"SUCCESS: All VoiceTut Egyptian Tashkeel files verified at {target}")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Download VoiceTut Egyptian Tashkeel weights")
    parser.add_argument("--force", action="store_true", help="Re-check and sync all files")
    args = parser.parse_args()

    try:
        ensure_weights(force=args.force)
    except Exception as exc:
        print(f"ERROR downloading model: {exc}", file=sys.stderr)
        print("Check your internet connection and re-run `python scripts/download_model.py` (downloads are resumable).", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

