#!/usr/bin/env bash
# Set up VoiceTut on a Linux GPU machine and speak one test sentence. Needs no API keys.
# Works from this repo's scripts/ folder, or copied alone to a fresh server
# (it then clones the standalone voice repo, which holds the same model files).
set -euo pipefail

MODEL=models/voicetut_egyptian_tashkeel
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ ! -f "$ROOT/$MODEL/inference.py" ]; then
    ROOT="$PWD/Arabic-Voice-Agent"
    [ -d "$ROOT" ] || git clone --depth 1 https://github.com/Ali-Developments/Arabic-Voice-Agent "$ROOT"
fi
cd "$ROOT"

nvidia-smi >/dev/null || { echo "No NVIDIA GPU found. Use a GPU instance."; exit 1; }

# Ubuntu 24.04 blocks system-wide pip (PEP 668), so uv goes into its own venv.
export PATH="$HOME/.uv-tool/bin:$PATH"
if ! command -v uv >/dev/null; then
    python3 -m venv "$HOME/.uv-tool" 2>/dev/null || {
        sudo apt-get update && sudo apt-get install -y python3-venv && python3 -m venv --clear "$HOME/.uv-tool"; }
    "$HOME/.uv-tool/bin/python" -m pip install uv
fi

# The TTS model has its own environment; voice_agent/config.py looks for it here.
PY="$ROOT/$MODEL/.venv/bin/python"
[ -x "$PY" ] || uv venv --python 3.12 "$ROOT/$MODEL/.venv"
uv pip install --python "$PY" torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124
uv pip install --python "$PY" -r requirements-tts.txt

"$PY" scripts/download_model.py

OUT="$ROOT/$MODEL/outputs/test.wav"
"$PY" "$MODEL/inference.py" --voice Abdelrahman --output "$OUT" \
    --text "أهلاً بيك، أنا المهندس السينيور. يلا نراجع الكود مع بعض."

echo
echo "Done. Download this file and listen to it: $OUT"
