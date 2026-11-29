"""One operator-bound room per worker; reuses existing audio adapters unchanged."""
import asyncio
import os
from dotenv import load_dotenv
from livekit import agents
from livekit.agents import Agent, AgentServer, AgentSession
from livekit.plugins import silero
from voice.voice_engine import VoiceEngine
from voice_agent.telemetry import TurnTracker
from voice_agent.config import (MIN_INTERRUPTION_DURATION, FALSE_INTERRUPTION_TIMEOUT,
                                MIN_ENDPOINTING_DELAY, MAX_ENDPOINTING_DELAY)

load_dotenv()
server = AgentServer()


class WorkplaceVoiceAgent(Agent):
    def __init__(self, engine):
        super().__init__(instructions="Speak only the selected workplace agent's public response.")
        self.engine = engine

    # Verified against https://docs.livekit.io/agents/logic/nodes/ and local SDK signature.
    async def llm_node(self, chat_ctx, tools, model_settings):
        latest = next((m for m in reversed(chat_ctx.items) if getattr(m, "role", None) == "user"), None)
        if latest and latest.text_content:
            async for text in self.engine.respond(latest.text_content):
                yield text


@server.rtc_session()
async def entrypoint(ctx: agents.JobContext):
    # Never accept arbitrary room metadata as backend identity or bearer token.
    expected_room = "workplace-" + os.environ["VOICE_SESSION_ID"]
    await ctx.connect()
    if ctx.room.name != expected_room:
        raise PermissionError("Voice worker is bound to a different session")
    engine = VoiceEngine.from_environment()
    tracker = TurnTracker(expected_room)
    stt, tts = await asyncio.to_thread(engine.components, tracker)
    session = AgentSession(vad=silero.VAD.load(), stt=stt, tts=tts,
        allow_interruptions=True, min_interruption_duration=MIN_INTERRUPTION_DURATION,
        false_interruption_timeout=FALSE_INTERRUPTION_TIMEOUT, resume_false_interruption=True,
        min_endpointing_delay=MIN_ENDPOINTING_DELAY, max_endpointing_delay=MAX_ENDPOINTING_DELAY,
        preemptive_generation=False)

    @session.on("user_state_changed")
    def user_state(event):
        if str(event.new_state) == "speaking":
            from uuid import uuid4
            tracker.start_turn(uuid4().hex)
            if engine.bridge.last_request_id:
                asyncio.create_task(engine.bridge.delivery(engine.bridge.last_request_id, "interrupted"))

    async def shutdown():
        await asyncio.to_thread(engine.close)
    ctx.add_shutdown_callback(shutdown)
    await session.start(room=ctx.room, agent=WorkplaceVoiceAgent(engine))


if __name__ == "__main__":
    agents.cli.run_app(server)
