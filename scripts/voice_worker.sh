#!/usr/bin/env bash
# Run the voice worker on the GPU server, after voice_setup.sh has succeeded there.
# Needs .env (LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, GROQ_API_KEY) in the project folder,
# and the backend reachable on 127.0.0.1:8000 (connect with: ssh -R 8000:127.0.0.1:8000 user@server).
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "Create $PWD/.env with the LiveKit and Groq keys first."; exit 1; }
curl -fsS -m 5 http://127.0.0.1:8000/ready >/dev/null || {
    echo "Backend not reachable. Reconnect with: ssh -R 8000:127.0.0.1:8000 ..."; exit 1; }

TTS="${TTS_HOME:-$HOME/Arabic-Voice-Agent}/models/voicetut_egyptian_tashkeel"
[ -x "$TTS/.venv/bin/python" ] || { echo "Run voice_setup.sh first."; exit 1; }
export TTS_PYTHON_EXE="$TTS/.venv/bin/python" TTS_MODEL_PATH="$TTS/weights"

export PATH="$HOME/.uv-tool/bin:$PATH"
[ -x .venv-voice/bin/python ] || uv venv --python 3.12 .venv-voice
uv pip install --python .venv-voice/bin/python -r requirements-voice.txt

exec .venv-voice/bin/python -m voice.livekit_worker dev
