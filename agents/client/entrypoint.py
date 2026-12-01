from collections.abc import AsyncIterator

from agents.client.pipeline import stream_client
from core.contracts import AgentRequest, AgentResult, AgentStreamEvent
from services.agent_runtime import consume
from services.agent_services import AgentServices


async def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]:
    if request.target_agent != "client":
        raise ValueError("Role mismatch")
    async for event in stream_client(request, services):
        yield event


async def run(request: AgentRequest, services: AgentServices) -> AgentResult:
    return await consume(stream(request, services), request)
