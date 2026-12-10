import os
from pathlib import Path
from dotenv import load_dotenv

LAB_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(LAB_ROOT / ".env")

LOGS_DIR = LAB_ROOT / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
METRICS_LOG_PATH = LOGS_DIR / "voice_agent_metrics.jsonl"
TRACES_LOG_PATH = LOGS_DIR / "voice_agent_traces.jsonl"

VOICETUT_DIR = LAB_ROOT / "models" / "voicetut_egyptian_tashkeel"
VOICETUT_SCRIPT = VOICETUT_DIR / "inference.py"


def _resolve_tts_python() -> Path:
    override = os.getenv("TTS_PYTHON_EXE", "").strip()
    if override:
        return Path(override)
    win_py = VOICETUT_DIR / ".venv" / "Scripts" / "python.exe"
    if win_py.exists():
        return win_py
    linux_py = VOICETUT_DIR / ".venv" / "bin" / "python"
    if linux_py.exists():
        return linux_py
    return win_py


VOICETUT_PYTHON = _resolve_tts_python()

# LLM Configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq").strip().lower()
LLM_MODEL = os.getenv("LLM_MODEL", os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")).strip()
LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "low").strip().lower()
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.35"))
LLM_MAX_COMPLETION_TOKENS = int(os.getenv("LLM_MAX_COMPLETION_TOKENS", "512"))

# STT Configuration
STT_PROVIDER = os.getenv("STT_PROVIDER", "groq").strip().lower()
GROQ_STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo").strip()

# VoiceTut Egyptian Tashkeel TTS (local subprocess or remote Modal GPU endpoint)
TTS_SPEAKER = os.getenv("TTS_SPEAKER", "Abdelrahman").strip()
TTS_NUM_STEPS = int(os.getenv("TTS_NUM_STEPS", "32"))
TTS_GUIDANCE_SCALE = float(os.getenv("TTS_GUIDANCE_SCALE", "2.0"))
TTS_REMOTE_URL = os.getenv("TTS_REMOTE_URL", "").strip()
TTS_REMOTE_API_KEY = os.getenv("TTS_REMOTE_API_KEY", "").strip()
TTS_REMOTE_TIMEOUT = float(os.getenv("TTS_REMOTE_TIMEOUT", "120"))

# Turn Detection & Behavior
AGENT_GREETING = os.getenv("AGENT_GREETING", "false").strip().lower() == "true"
MIN_ENDPOINTING_DELAY = float(os.getenv("MIN_ENDPOINTING_DELAY", "0.85"))
MAX_ENDPOINTING_DELAY = float(os.getenv("MAX_ENDPOINTING_DELAY", "3.5"))
MIN_INTERRUPTION_DURATION = float(os.getenv("MIN_INTERRUPTION_DURATION", "0.5"))
FALSE_INTERRUPTION_TIMEOUT = float(os.getenv("FALSE_INTERRUPTION_TIMEOUT", "1.5"))

