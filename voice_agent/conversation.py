import os
from typing import Annotated, Dict, List, TypedDict

from langchain_core.messages import BaseMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from voice_agent.config import (
    LLM_MAX_COMPLETION_TOKENS,
    LLM_MODEL,
    LLM_REASONING_EFFORT,
    LLM_TEMPERATURE,
)

SYSTEM_PROMPT = (
    "You are a friendly, intelligent Egyptian Arabic voice assistant from Cairo. "
    "Always respond in natural Egyptian Arabic (Masri dialect) like a real Egyptian person, "
    "never in formal Modern Standard Arabic or other Arabic dialects unless explicitly requested. "
    "Understand casual speech, technical topics, and Arabic-English code-switching naturally. "
    "Keep responses conversational, clear, and concise for ordinary questions, while giving complete, "
    "helpful explanations when the user asks for details. "
    "Handle corrections, follow-up questions, and spontaneous topic changes smoothly without repeating greetings. "
    "Output plain spoken text only: no Markdown, no asterisks, no numbered or bulleted lists, and no emojis. "
    "Never pretend to have performed actions you did not perform."
)


class ConversationState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


def build_llm():
    from langchain_groq import ChatGroq

    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("GROQ_API_KEY is missing in .env")

    kwargs = {
        "model": LLM_MODEL,
        "temperature": LLM_TEMPERATURE,
        "max_tokens": LLM_MAX_COMPLETION_TOKENS,
        "streaming": True,
    }
    if "gpt-oss" in LLM_MODEL:
        kwargs["reasoning_effort"] = LLM_REASONING_EFFORT

    return ChatGroq(**kwargs), "groq", LLM_MODEL


def create_egyptian_graph():
    """
    LiveKit ChatContext is the authoritative spoken history.
    LangGraph runs in-process per turn without duplicating a second checkpointer history.
    """
    llm, _provider, _model_name = build_llm()

    def egyptian_assistant(state: ConversationState) -> Dict[str, List[BaseMessage]]:
        msgs = list(state["messages"])
        non_sys = [m for m in msgs if not isinstance(m, SystemMessage)]
        clean_msgs: List[BaseMessage] = [SystemMessage(content=SYSTEM_PROMPT)] + non_sys
        response = llm.invoke(clean_msgs)
        return {"messages": [response]}

    builder = StateGraph(ConversationState)
    builder.add_node("egyptian_assistant", egyptian_assistant)
    builder.add_edge(START, "egyptian_assistant")
    builder.add_edge("egyptian_assistant", END)
    return builder.compile()

