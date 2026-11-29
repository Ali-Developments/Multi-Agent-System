from langchain_openai import ChatOpenAI
from core.config import settings


def build_llm():
    cfg = settings()
    if not cfg.llm_api_key:
        raise RuntimeError("LLM_API_KEY is required; no offline agent fallback")
    return ChatOpenAI(
        api_key=cfg.llm_api_key,
        base_url=cfg.llm_base_url,
        model=cfg.llm_model,
        temperature=0.2,
        max_tokens=2800,
        reasoning_effort="low" if "gpt-oss" in cfg.llm_model else None,
        timeout=60,
        max_retries=5,
        # The shared Windows environment has an incompatible optional zstd
        # decoder. Negotiate standard gzip rather than advertising that codec.
        default_headers={"Accept-Encoding": "gzip, deflate"},
    )
