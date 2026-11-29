from core.contracts import AgentRequest, AgentResult, AgentStreamEvent
from services.agent_services import AgentServices
from services.agent_runtime import stream_agent, consume
from agents.client.prompts import PROMPT
from typing import AsyncIterator

async def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]:
    if request.target_agent != "client":
        raise ValueError("Role mismatch")
    async for event in stream_agent(request, services, PROMPT):
        yield event

async def run(request: AgentRequest, services: AgentServices) -> AgentResult:
    return await consume(stream(request, services), request)
