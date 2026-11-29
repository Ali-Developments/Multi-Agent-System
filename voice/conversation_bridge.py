import hashlib
import hmac
import json
from uuid import uuid4
import httpx


class ConversationBridge:
    def __init__(self, base_url, token, session_id, conversation_id, role, *, auth_scheme="Bearer"):
        if role not in ("client", "pm", "senior", "qa"):
            raise ValueError("Unsupported voice role")
        self.base_url = base_url
        self.token = token
        self.session_id = session_id
        self.conversation_id = conversation_id
        self.role = role
        self.auth_scheme = auth_scheme
        self.last_request_id = None

    @classmethod
    def for_worker_secret(cls, base_url, livekit_secret, session_id, conversation_id, role):
        sig = hmac.new(
            livekit_secret.encode(), b"workplace-voice-worker-v1", hashlib.sha256
        ).hexdigest()
        return cls(
            base_url,
            sig,
            session_id,
            conversation_id,
            role,
            auth_scheme="VoiceWorker",
        )

    def _headers(self):
        return {"Authorization": f"{self.auth_scheme} {self.token}"}

    async def respond(self, transcript):
        request_id = str(uuid4())
        self.last_request_id = request_id
        terminal = False
        public = ""
        endpoint = (
            "/voice/internal/stream"
            if self.auth_scheme == "VoiceWorker"
            else f"/agents/{self.role}/stream"
        )
        payload = (
            {
                "request_id": request_id,
                "session_id": self.session_id,
                "conversation_id": self.conversation_id,
                "role": self.role,
                "message": transcript,
            }
            if self.auth_scheme == "VoiceWorker"
            else {
                "request_id": request_id,
                "session_id": self.session_id,
                "conversation_id": self.conversation_id,
                "channel": "voice",
                "message": transcript,
            }
        )
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=180,
            headers=self._headers(),
        ) as client:
            async with client.stream("POST", endpoint, json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    event = json.loads(line[6:])
                    if terminal:
                        raise RuntimeError("Event after terminal outcome")
                    if event["type"] == "text_delta":
                        public += event["text"]
                        yield event["text"]
                    elif event["type"] == "error":
                        raise RuntimeError("Backend agent failed")
                    elif event["type"] == "final":
                        terminal = True
                        if public != event["result"]["reply"]:
                            raise RuntimeError("Incomplete public response")
        if not terminal:
            raise RuntimeError("Backend stream ended without terminal outcome")

    async def delivery(self, request_id, status):
        endpoint = (
            f"/voice/internal/delivery/{request_id}"
            if self.auth_scheme == "VoiceWorker"
            else f"/messages/{request_id}/delivery"
        )
        payload = (
            {"session_id": self.session_id, "status": status}
            if self.auth_scheme == "VoiceWorker"
            else {"status": status}
        )
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=10,
            headers=self._headers(),
        ) as client:
            response = await client.post(endpoint, json=payload)
            response.raise_for_status()
