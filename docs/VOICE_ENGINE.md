# Preserved Egyptian Arabic Voice Engine Integration

## 1. Local Paths and Approved Configuration

- **Local Voice Engine Sources Inspected**:
  - `D:\Competitions\AOU\Simulation work\Arabic-Voice-Agent`
  - `D:\Competitions\AOU\Simulation work\Egyptian-Voice-AI-Lab`
  - Local integrated copy: `voice_agent/` and `models/voicetut_egyptian_tashkeel/`
- **Isolated GPU Python Environment**:
  - `D:\Competitions\AOU\Simulation work\Egyptian-Voice-AI-Lab\models\.venv_omnivoice\Scripts\python.exe`
- **Approved Model & Prosody Parameters** ([voice/profiles.py](file:///d:/Competitions/AOU/Multi-Agent-System/voice/profiles.py), [voice_agent/config.py](file:///d:/Competitions/AOU/Multi-Agent-System/voice_agent/config.py)):
  - **Model**: `masterofaudio2077/voicetut-egyptian-tashkeel` (local checkpoint under `models/voicetut_egyptian_tashkeel/weights`, no redownload)
  - **Reference Speakers (one per agent, 2026-12-08)**: Client `Omar`, PM `Asmaa`, Senior `Abdelrahman`, QA `Yasmin` (`SPEAKERS` in `voice/profiles.py`; cached `VoiceClonePrompt` per speaker). Steps and guidance stay `32` / `2.0` for all roles; `VoiceEngine` only checks those two values.
  - **Inference Steps**: `32` (`num_step = 32`)
  - **Guidance Scale**: `2.0`
  - **Sentence Segmentation**: Natural sentence boundaries only (`. ! ? ؟ \n` with `min_sentence_len = 24`); no aggressive comma splitting
  - **STT**: Existing Groq Whisper STT (`whisper-large-v3-turbo`), 16 kHz mono PCM16 upload
  - **VAD**: Silero VAD via LiveKit Agents 1.9.0

## 2. Public Integration Facade (`voice/voice_engine.py`)

```mermaid
flowchart LR
    Mic[Microphone] --> LK[LiveKit Room]
    LK --> STT[Existing Groq Whisper STT 16 kHz PCM16]
    STT --> Bridge[ConversationBridge]
    Bridge --> API["POST /agents/{role}/stream (SSE)"]
    API --> Svc[Shared AgentService]
    Svc --> Agent[Selected Role Agent Entrypoint]
    Agent --> Stream[Public Streaming Text]
    Stream --> Tokenizer[ArabicEnglishSentenceTokenizer]
    Tokenizer --> Worker[Persistent VoiceTut CUDA Worker]
    Worker --> Play[24 kHz Audio Playback]
```

- Individual agents (`agents/{client,pm,senior,qa}/`) never import LiveKit, STT, or TTS modules.
- Both text chat and voice use the exact same `AgentService`, role entrypoint, session scope, and PostgreSQL conversation history.
- No extra generic voice LLM sits in front of the selected role agent; `WorkplaceVoiceAgent.llm_node` forwards the user transcript directly through `VoiceEngine.respond()`.
- One shared persistent GPU worker process (`VoiceTutWorkerClient`) serves TTS synthesis without reloading model weights across turns.

## 3. Verification Results (Senior Agent Voice Synthesis)

Verified end-to-end from a live Senior Engineer Agent (`channel="voice"`) streaming response through `VoiceTutWorkerClient` on NVIDIA RTX 4060 CUDA (`artifacts/tts-verification.json` and `artifacts/senior-voice.wav`):

- **Request ID**: `9c1a6288-6860-4b81-8730-5569d3ff8b4e`
- **Role**: `senior`
- **Speaker / Steps / Guidance**: `Abdelrahman` / `32` steps / `2.0`
- **Output Sample Rate**: `24,000 Hz`
- **Generated Audio Duration**: `25.16 s`
- **CUDA Inference Time**: `5.747 s` (`RTF = 0.228`)
- **Cold Load Time**: `8.023 s`
- **Peak Allocated VRAM**: `2,294.0 MB`

*Note*: Automated verification exercises live Senior Agent streaming and local GPU VoiceTut WAV synthesis. Physical human microphone capture, live WebRTC room listening, and subjective Masri listening evaluation require a human operator in a LiveKit client.

## 4. Live Calls and Voice Interview (2026-12-08)

- **Call button** (`frontend/src/components/VoiceCall.tsx`): joins `workplace-<session_uuid>-<role>` through `POST /voice/token`. Status comes from the agent's `lk.agent.state` attribute (connecting, getting ready, listening, thinking, speaking). It also shows an incoming-call card (Answer/Decline) when QA or the Senior "calls".
- **Worker** (`voice/livekit_worker.py`, `python -m voice.livekit_worker dev`): LiveKit Agents 1.9.0 needs an LLM on the session or no reply is produced, so `BackendRepliesLLM` is a placeholder and the real reply comes from `POST /voice/internal/stream`. The first greeting is non-interruptible, and the agent deletes the room when the call closes. QA uses longer endpointing (2.5 s / 6 s).
- **Spoken interview** (`services/voice_interview.py`): called from `main.py::voice_internal_stream` before the normal agent path. While a QA interview is pending it asks each question aloud (in Egyptian Arabic), classifies each turn with an LLM as an answer or small talk (so "repeat the question" is not graded), stores `voice_answers`, then grades through `services/interview.py::submit_answers` (shared with typed answers). The Senior reads the open discussion the same way. Every spoken turn is saved to the ticket chat.
- **Chat style**: `services/agent_runtime.py` adds a conversation instruction to `user_message` events, so agents answer what was said instead of reciting reports.
- **GPU server setup** (Linux, tested on a KodeKloud KodeBox Tesla T4, Ubuntu 24.04): `bash scripts/voice_setup.sh` (clones `Arabic-Voice-Agent` if needed, builds the venvs, downloads weights for the 4 speakers with `scripts/download_model.py`, synthesizes one test sentence). Then `bash scripts/voice_worker.sh` runs the worker. It needs `~/devsim/.env` (LiveKit and Groq keys), `TTS_PYTHON_EXE` and `TTS_MODEL_PATH`, and the backend reachable on port 8000, for example `ssh -o ServerAliveInterval=30 -R 8000:127.0.0.1:8000 <server>` from the laptop. The server IP changes on each restart. If the SSH tunnel drops the worker loses the backend and the agent goes silent: reconnect and rerun the script.
- **Known limits**: STT is Groq Whisper turbo with a forced Arabic prompt and mishears often (`GROQ_STT_MODEL=whisper-large-v3` helps; a better or fine-tuned model is planned). Each call takes about 10-15 s to start because the TTS model reloads (cold first load about 36 s). Agents never execute code, so QA and Senior say tests were not executed. The call card can look stale if the worker dies. `/voice/internal/delivery/{id}` returns 404 for scripted turns (harmless).
