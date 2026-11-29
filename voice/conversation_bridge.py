import json
from uuid import uuid4
import httpx


class ConversationBridge:
    def __init__(self, base_url, token, session_id, conversation_id, role):
        if role not in ("client", "pm", "senior", "qa"):
            raise ValueError("Unsupported voice role")
        self.base_url = base_url
        self.token = token
        self.session_id = session_id
        self.conversation_id = conversation_id
        self.role = role
        self.last_request_id = None

    async def respond(self, transcript):
        request_id = str(uuid4())
        self.last_request_id = request_id
        terminal = False
        public = ""
        async with httpx.AsyncClient(base_url=self.base_url, timeout=180,
                                     headers={"Authorization": "Bearer " + self.token}) as client:
            async with client.stream("POST", f"/agents/{self.role}/stream", json={
                "request_id": request_id, "session_id": self.session_id,
                "conversation_id": self.conversation_id, "channel": "voice", "message": transcript}) as response:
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
        async with httpx.AsyncClient(base_url=self.base_url, timeout=10,
                                     headers={"Authorization": "Bearer " + self.token}) as client:
            response = await client.post(f"/messages/{request_id}/delivery", json={"status": status})
            response.raise_for_status()
