# Stage 9: Streaming Progress and Voice Integration

**Priority:** P1 (T01–T07), P2 (T08–T10) · **Owner:** Backend owner (status events, relay hardening, compose/env) + Ali (voice engine, GPU host, VoiceTut) + frontend owner (voice room UI) · **Depends on:** S3, S4 (for UI) · **Needs decisions:** D-05, D-07

## Objective
1. Make waiting for agents feel alive without leaking unvalidated text (status events).
2. Bring Egyptian Arabic voice back into the product for at least one role, with a reliable fallback for the demo.

## Context you need (self-contained)
- SSE endpoint `POST /agents/{role}/stream`: `AgentService.stream` runs the whole agent first, then yields `text_delta(full reply)` and `final(result)`, or `error`. `AgentStreamEvent.type` already allows `"status"` (with `text`).
- `services/agent_runtime.py build_graph` nodes: `reason` (LLM with tools) → `tools` (`repository_tree`, `read_file`, `submission_content`) → … → `finalize` (JSON). Each node knows what it is doing, so status events can be emitted from there.
- The QA entrypoint suppresses `text_delta` until validation finishes; status events are safe to pass through.
- Voice architecture:
  - `POST /voice/token {session_id, role}` returns a LiveKit JWT for room `workplace-<session>-<role>` (needs `LIVEKIT_API_KEY/SECRET/URL` and the `voice-api` extra).
  - The voice worker (`voice/livekit_worker.py`, `voice_agent/*`) joins rooms. It uses Silero VAD + Groq Whisper STT, sends text to the backend through `ConversationBridge` → `POST /voice/internal/stream` (auth: `VoiceWorker <hmac(LIVEKIT_API_SECRET, "workplace-voice-worker-v1")>`), gets the reply via SSE, and synthesizes speech with the VoiceTut GPU worker (`voice_agent/tts_worker.py`, separate venv via `TTS_PYTHON_EXE`).
  - Delivery is reported via `/voice/internal/delivery/{request_id}`.
- Constraints (AGENTS.md): VoiceTut model, speaker `Abdelrahman`, 32 steps, guidance 2.0 and sentence segmentation must not change. Never redownload checkpoints. Role agents never import voice libraries.
- Voice replies: `stream_agent` policy says voice replies must be natural Egyptian Arabic plain text. The Client pipeline has `to_spoken` flattening.
- No frontend voice page exists now. Reference: `git show 964e0f5^:frontend/src/components/voice/VoicePage.tsx` (livekit-client 2.9; the dependency is still in `frontend/package.json`).
- B13: the worker credential is a constant HMAC that can call `/voice/internal/stream` for **any** session.

## Tasks

| ID | Pri | Task | Files | Depends | Parallel |
|---|---|---|---|---|---|
| S9-T01 | P1 | **D-05 A status events.**<br>• Add an optional `progress` callback/queue to `stream_agent` and `build_graph`: emit `status` on each tool call ("Reading `tinydb/operations.py`", "Reading your submission") and before `finalize` ("Writing reply").<br>• `AgentService.stream` must forward events **while** the agent runs. Today it awaits `run()` first, so it needs a queue-based fan-out while keeping single execution and idempotent persistence.<br>**Ali/Ziad review** (shared runtime). | `services/agent_runtime.py`, `services/agent_service.py` | S3 | T04 |
| S9-T02 | P1 | Workflow progress for reviews: record `pipeline_stage` transitions in `Event.result.progress[]` (or derive them from rows as in S3) plus the current QA tool activity, so the Reviews tab can show "QA is checking criterion 2 of 3". Keep it minimal. | `core/orchestrator.py`, `services/workspace_service.py` | T01 | — |
| S9-T03 | P1 | Frontend: render `status` events as a single updating line under the pending message; keep the final text replacement atomic. | `frontend/src/pages/workspace/Team.tsx` | T01, S4-T04 | — |
| S9-T04 | P1 | **Voice host bring-up (Ali).**<br>• Linux support or confirmation of the Windows GPU host.<br>• `scripts/start_voice.sh` equivalent; env checklist (`LIVEKIT_*`, `GROQ_API_KEY`, `TTS_PYTHON_EXE`, `VOICE_BACKEND_URL` pointing at the demo backend).<br>• Network path from the GPU host to the backend (same LAN or tunnel). | `scripts/`, `docs/VOICE_ENGINE.md` | D-07 | T01 |
| S9-T05 | P1 | Minimal voice room UI for 1–2 roles (recommend Client and Senior): join via `/voice/token`, mic permission, speaking/listening/thinking states (`PRODUCT.md`: the role's voice state must be clear), Arabic transcript rendered RTL-safe, leave button. | `frontend/src/pages/workspace/Voice.tsx` | S4-T01, T04 | T06 |
| S9-T06 | P1 | **Fix B13.** Replace the constant HMAC with a per-request signature: `HMAC(secret, f"{ts}.{session_id}.{role}.{body_sha256}")` with a ±60 s window, **and** require that the room's participant metadata user matches the session owner (the worker passes the participant identity, and the backend checks `session.user_id`). Keep backward compatibility behind a flag during rollout. **Ali.** | `main.py`, `voice/conversation_bridge.py` | — | T05 |
| S9-T07 | P1 | **Human voice test + fallback.** One real mic → STT → agent → TTS → speaker session per enabled role. Record latency per hop. Capture a 60–90 s screen recording as the demo fallback. | docs, recording (not committed) | T04, T05 | — |
| S9-T08 | P2 | Voice for all four roles; persisted voice transcripts in the team timeline. | — | T07 | — |
| S9-T09 | P2 | D-05 C: token streaming for consultation chat only (Senior/Client), with a validated final replacement; never for official reviews or voice. | `services/agent_runtime.py` | T01 | — |
| S9-T10 | P2 | Server→client push (SSE) for workspace updates instead of polling. | `main.py`, frontend | S3 | — |

## DB / API changes
- SSE adds `status` events (already in the contract).
- Voice relay auth header format changes (T06).
- No schema change.

## Testing requirements
- Unit: the status-event fan-out preserves single execution (the agent is called once even if the client disconnects); `final` is always last; persistence happens once.
- Unit: the new HMAC rejects stale timestamps, mismatched sessions and replays (nonce cache optional).
- Existing `tests/test_voice_streaming.py` keeps passing; add a relay test for B13.
- Manual: T07 human test.

## Acceptance criteria / Definition of done
- [ ] During a Senior reply that reads files, the UI shows at least one meaningful status update before the answer.
- [ ] No unvalidated model text is ever shown or spoken (QA and voice).
- [ ] At least one role is reachable by voice from the workspace on the demo setup, **or** the recorded fallback is ready and rehearsed.
- [ ] The voice worker credential can't drive arbitrary sessions.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| GPU host unavailable on demo day | Recorded fallback (T07); voice isn't on the P0 path |
| LiveKit / network issues at the venue | Mobile hotspot; test at the venue; fallback video |
| Status fan-out reintroduces double execution | A single task produces events into a queue; tests assert one LLM call |
