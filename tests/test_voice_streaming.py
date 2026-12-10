"""Unit and integration tests for the independent Egyptian Voice Engine facade and ConversationBridge."""
import json
import httpx
import pytest
from voice.conversation_bridge import ConversationBridge
from voice.voice_engine import VoiceEngine, parse_workplace_room
from voice.profiles import PROFILES, SPEAKERS


def test_approved_voice_profiles_preserved():
    assert set(PROFILES.keys()) == {"client", "pm", "senior", "qa"}
    assert len(set(SPEAKERS.values())) == 4
    for role, profile in PROFILES.items():
        assert profile["speaker"] == SPEAKERS[role], f"Role {role} speaker changed"
        assert profile["num_step"] == 32, f"Role {role} inference steps changed"
        assert profile["guidance_scale"] == 2.0, f"Role {role} guidance scale changed"
        assert profile["model"] == "masterofaudio2077/voicetut-egyptian-tashkeel"


def test_dynamic_workplace_room_parsing_and_isolation(monkeypatch):
    sid = "377fea31-f16a-411a-aeca-f6fb2948fd22"
    for role in ("client", "pm", "senior", "qa"):
        parsed_sid, parsed_role, conv_id = parse_workplace_room(f"workplace-{sid}-{role}")
        assert parsed_sid == sid
        assert parsed_role == role
        assert len(conv_id) == 36
    # Legacy room without role suffix defaults to default_role
    parsed_sid, parsed_role, _ = parse_workplace_room(f"workplace-{sid}", default_role="senior")
    assert parsed_sid == sid
    assert parsed_role == "senior"
    with pytest.raises(PermissionError):
        parse_workplace_room("untrusted-room-name")

    monkeypatch.setenv("LIVEKIT_API_SECRET", "test-secret")
    monkeypatch.delenv("VOICE_SESSION_ID", raising=False)
    eng = VoiceEngine.for_room(f"workplace-{sid}-pm")
    assert eng.bridge.role == "pm"
    assert eng.bridge.session_id == sid
    assert eng.bridge.auth_scheme == "VoiceWorker"



def test_conversation_bridge_rejects_invalid_role():
    with pytest.raises(ValueError, match="Unsupported voice role"):
        ConversationBridge("http://127.0.0.1:8000", "tok", "sess", "conv", "invalid_role")


@pytest.mark.anyio
async def test_voice_engine_streaming_completion_and_truncation_detection(monkeypatch):
    valid_reply = "أهلاً بيك يا باشمهندس، تعال نراجع دالة setdefault في ملف operations.py."
    sse_lines = [
        "data: " + json.dumps({"type": "text_delta", "text": valid_reply}, ensure_ascii=False),
        "data: "
        + json.dumps(
            {
                "type": "final",
                "text": "",
                "result": {
                    "request_id": "11111111-1111-1111-1111-111111111111",
                    "agent_role": "senior",
                    "status": "success",
                    "reply": valid_reply,
                    "structured_data": {"reply": valid_reply, "evidence": [], "verdict": "mentoring", "findings": []},
                    "proposed_events": [],
                    "evidence_references": [],
                    "error": None,
                },
                "error": None,
            },
            ensure_ascii=False,
        ),
    ]

    class FakeStreamResponse:
        def __init__(self, lines):
            self._lines = lines

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        def raise_for_status(self):
            return None

        async def aiter_lines(self):
            for line in self._lines:
                yield line

    class FakeAsyncClient:
        lines_to_return = sse_lines

        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        def stream(self, method, url, json=None):
            return FakeStreamResponse(self.lines_to_return)

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    bridge = ConversationBridge("http://127.0.0.1:8000", "tok", "sess", "conv", "senior")
    engine = VoiceEngine(bridge)

    chunks = []
    async for chunk in engine.respond("اشرحلي الكود"):
        chunks.append(chunk)
    assert "".join(chunks) == valid_reply

    # Truncated stream without terminal final event must raise RuntimeError
    FakeAsyncClient.lines_to_return = [sse_lines[0]]
    with pytest.raises(RuntimeError, match="without terminal outcome"):
        async for _ in engine.respond("اشرحلي الكود"):
            pass


def test_voicetut_worker_client_remote_modal_synthesis(monkeypatch, tmp_path):
    from voice_agent.tts_worker import VoiceTutWorkerClient

    calls = []
    fake_wav = b"RIFF\x24\x00\x00\x00WAVEfmt "

    class FakeResponse:
        status_code = 200
        content = fake_wav
        headers = {"x-sample-rate": "24000", "x-inference-time-s": "0.85", "x-audio-duration-s": "2.1"}
        text = ""

    class FakeHttpClient:
        def __init__(self, **kwargs):
            pass

        def post(self, url, json=None, headers=None):
            calls.append((url, json, headers))
            if json["text"] == "fail":
                resp = FakeResponse()
                resp.status_code = 401
                resp.text = "Invalid token"
                return resp
            return FakeResponse()

        def close(self):
            pass

    monkeypatch.setattr(httpx, "Client", FakeHttpClient)

    client = VoiceTutWorkerClient(
        speaker="Yasmin",
        num_step=32,
        guidance_scale=2.0,
        remote_url="https://example--devsim-voicetut-tts-synthesize.modal.run",
        remote_api_key="modal-secret-token",
    )
    assert client.start_and_load() == 0.0

    out_wav = tmp_path / "qa_reply.wav"
    res = client.synthesize_to_wav("أهلاً بيك", out_wav)
    assert out_wav.read_bytes() == fake_wav
    assert res["ok"] is True
    assert res["inference_time_s"] == 0.85
    assert calls[0][1]["voice"] == "Yasmin"
    assert calls[0][2]["Authorization"] == "Bearer modal-secret-token"

    with pytest.raises(RuntimeError, match="Remote VoiceTut TTS failed \\(401\\)"):
        client.synthesize_to_wav("fail", tmp_path / "fail.wav")
    client.close()

