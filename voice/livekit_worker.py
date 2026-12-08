"""Dynamic room-and-role routed LiveKit worker sharing a single persistent GPU VoiceTut worker."""
import asyncio
from dotenv import load_dotenv
from livekit import agents
from livekit.agents import Agent, AgentServer, AgentSession, llm
from livekit.plugins import silero
from voice.voice_engine import VoiceEngine
from voice_agent.telemetry import TurnTracker
from voice_agent.config import (
    MIN_INTERRUPTION_DURATION,
    FALSE_INTERRUPTION_TIMEOUT,
    MIN_ENDPOINTING_DELAY,
    MAX_ENDPOINTING_DELAY,
)

load_dotenv()
server = AgentServer()


class BackendRepliesLLM(llm.LLM):
    """Placeholder: LiveKit skips the reply when a session has no LLM, so llm_node never runs."""

    def chat(self, **kwargs):
        raise NotImplementedError("Replies come from WorkplaceVoiceAgent.llm_node")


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
    await ctx.connect()
    engine = VoiceEngine.for_room(ctx.room.name)
    tracker = TurnTracker(ctx.room.name)
    stt, tts = await asyncio.to_thread(engine.components, tracker)
    # An interview answer has pauses to think; do not cut it into two answers.
    patient = engine.bridge.role == "qa"
    session = AgentSession(
        vad=silero.VAD.load(),
        stt=stt,
        llm=BackendRepliesLLM(),
        tts=tts,
        allow_interruptions=True,
        min_interruption_duration=MIN_INTERRUPTION_DURATION,
        false_interruption_timeout=FALSE_INTERRUPTION_TIMEOUT,
        resume_false_interruption=True,
        min_endpointing_delay=2.5 if patient else MIN_ENDPOINTING_DELAY,
        max_endpointing_delay=6.0 if patient else MAX_ENDPOINTING_DELAY,
        preemptive_generation=False,
    )

    @session.on("user_state_changed")
    def user_state(event):
        if str(event.new_state) == "speaking":
            from uuid import uuid4

            tracker.start_turn(uuid4().hex)
            if engine.bridge.last_request_id:
                asyncio.create_task(
                    engine.bridge.delivery(engine.bridge.last_request_id, "interrupted")
                )

    async def shutdown():
        await asyncio.to_thread(engine.close)

    ctx.add_shutdown_callback(shutdown)

    # Without this the agent stays in the room after hang-up, deaf, and the next call joins it
    # instead of getting a new agent.
    @session.on("close")
    def closed(_event):
        ctx.delete_room()
        ctx.shutdown()

    await session.start(room=ctx.room, agent=WorkplaceVoiceAgent(engine))
    # The agent speaks first. Same marker as services.voice_interview.CALL_STARTED.
    # Not interruptible: it takes a moment to prepare, and mic noise would silently cancel it.
    session.say(engine.respond("[call-started]"), allow_interruptions=False)


if __name__ == "__main__":
    agents.cli.run_app(server)
