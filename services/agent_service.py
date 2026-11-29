import hashlib
import json
from sqlalchemy import select
from database.connection import transaction
from database.models import Event, Message
from core.contracts import AgentResult, AgentStreamEvent
from core.orchestrator import direct_graph
from services.agent_services import AgentServices


def fingerprint(request):
    return hashlib.sha256(json.dumps(request.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()


class AgentService:
    def __init__(self, registry):
        self.registry = registry

    def prepare(self, request):
        services = AgentServices(request)
        with transaction() as db:
            # Session row lock serializes request claims, including simultaneous retries.
            from database.models import Session
            db.execute(select(Session).where(Session.id == request.session_id).with_for_update())
            key = f"chat:{request.request_id}"
            event = db.scalar(select(Event).where(Event.event_key == key))
            if event:
                if event.session_id != request.session_id or event.payload["fingerprint"] != fingerprint(request):
                    raise PermissionError("Request identifier already used")
                if event.status == "done":
                    return services, AgentResult.model_validate(event.result)
                raise ValueError("Request already attempted; use a new request ID to explicitly retry")
            db.add(Event(event_key=key, session_id=request.session_id, kind="chat", status="running",
                         correlation_id=request.correlation_id, payload={"fingerprint": fingerprint(request)}))
            db.add(Message(session_id=request.session_id, request_id=request.request_id,
                           conversation_id=request.conversation_id, agent_role=request.target_agent,
                           sender="user", channel=request.channel, content=request.message, delivery_status="received"))
        return services, None

    def finish(self, request, result=None, error=None):
        with transaction() as db:
            event = db.scalar(select(Event).where(Event.event_key == f"chat:{request.request_id}").with_for_update())
            event.status = "done" if result and result.status == "success" else "failed"
            event.error = error or (result.error if result else None)
            if result:
                event.result = result.model_dump(mode="json")
            if result and result.status == "success":
                db.add(Message(session_id=request.session_id, request_id=request.request_id,
                               conversation_id=request.conversation_id, agent_role=request.target_agent,
                               sender="assistant", channel=request.channel, content=result.reply,
                               delivery_status="generated_unknown" if request.channel == "voice" else "generated"))

    async def run(self, request):
        services, cached = self.prepare(request)
        if cached:
            return cached
        try:
            state = await direct_graph(request, services, self.registry).ainvoke({"request_id": str(request.request_id)})
            result = state["result"]
            self.finish(request, result)
            return result
        except BaseException:
            self.finish(request, error="execution_cancelled_or_failed")
            raise

    async def stream(self, request):
        # Same graph and single execution as non-streaming. Baseline buffers validated output.
        result = await self.run(request)
        if result.status == "error":
            yield AgentStreamEvent(type="error", error=result.error)
        else:
            yield AgentStreamEvent(type="text_delta", text=result.reply)
            yield AgentStreamEvent(type="final", result=result)
