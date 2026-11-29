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
  - **Reference Speaker**: `Abdelrahman` (`Abdelrahman_clean.wav`, cached `VoiceClonePrompt`)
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
