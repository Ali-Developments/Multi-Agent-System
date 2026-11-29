# Shared Egyptian Arabic Voice Engine

## Boundary
`voice/voice_engine.py` is the public voice integration facade, not a giant file containing every voice implementation. Keep the existing LiveKit worker, STT adapter, TTS adapter, persistent GPU worker and configuration behind it. Agents return text / public text streams; they never import LiveKit or TTS.

```
Mic -> LiveKit + existing STT -> authenticated agent service stream
    -> selected role / LangGraph + tools -> public text deltas
    -> natural sentence buffer -> VoiceTut -> LiveKit playback
```
Text chat and voice use the same role implementation, task and authorized conversation context. Avoid duplicated history and a second generic LLM inside the voice pipeline. For cross-process communication use an authenticated internal streaming interface, not shared Python objects across processes. Isolate sessions and conversations. Account for interrupted playback in history; do not assume unplayed output was heard.

## Existing local implementation to inspect
Search `D:\Competitions\AOU\Simulation work\Arabic-Voice-Agent` and `D:\Competitions\AOU\Simulation work\Egyptian-Voice-AI-Lab`. Reuse local model files, environments and approved settings; do not clone from GitHub or redownload the TTS. Verify paths and versions rather than blindly assuming them.

Approved baseline from prior tests:
- TTS: masterofaudio2077/voicetut-egyptian-tashkeel; Abdelrahman speaker; 32 inference steps; cached VoiceClonePrompt.
- Natural sentence-only segmentation; previous minimum 24 characters; no aggressive comma splitting.
- Persistent RTX 4060 CUDA worker; 24 kHz mono PCM output.
- Existing working Groq Whisper STT, 16 kHz PCM16 input; retain existing VAD and interruption behavior.
- Existing default GPT-OSS 20B low reasoning for the conversational brain, now accessed through role agents rather than a duplicate voice LLM.

Keep one bounded shared TTS runtime (one GPU model copy where practical), ordered audio jobs, generation IDs, stale audio rejection, cancellation and final flush. Do not change voice quality settings for speed. Different speakers are optional later and require listening validation.

## Verification
Test real STT-to-agent-to-TTS-to-LiveKit flow, selected role switching, shared text/voice context, interruption and no leaked tool outputs. Verify actual model/speaker and GPU usage. Distinguish first audio publication from human audible playback. Prior experimental 2.735 s average is not a final restored-config measurement. Physical microphone and human listening quality remain unverified until actually performed.
