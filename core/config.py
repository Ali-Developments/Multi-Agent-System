from functools import lru_cache
import os
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173,"
    "http://127.0.0.1:5173,"
    "http://localhost:4173,"
    "http://127.0.0.1:4173"
)


def normalize_database_url(value: str) -> str:
    """Normalize standard postgres:// and postgresql:// URLs to postgresql+psycopg:// safely."""
    if not isinstance(value, str):
        raise TypeError("PostgreSQL DATABASE_URL must be a string")
    cleaned = value.strip()
    lower = cleaned.lower()
    if lower.startswith("postgres://"):
        normalized = "postgresql+psycopg://" + cleaned[len("postgres://") :]
    elif lower.startswith("postgresql://"):
        normalized = "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    elif lower.startswith("postgresql+psycopg://"):
        normalized = "postgresql+psycopg://" + cleaned[len("postgresql+psycopg://") :]
    else:
        raise ValueError("PostgreSQL with psycopg is required")

    try:
        parsed = urlsplit(normalized)
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("Invalid PostgreSQL DATABASE_URL format") from exc

    if not parsed.netloc and not parsed.path.strip("/"):
        raise ValueError("PostgreSQL DATABASE_URL must include a host or database")
    return normalized


def parse_cors_origins(value: str) -> list[str]:
    """Parse and validate comma-separated CORS origins without wildcards."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("CORS_ORIGINS must contain at least one valid HTTP(S) origin")

    origins: list[str] = []
    seen: set[str] = set()
    for raw_item in value.split(","):
        origin = raw_item.strip()
        if not origin:
            raise ValueError("CORS_ORIGINS contains an empty origin entry")
        if "*" in origin:
            raise ValueError("Wildcard CORS origins are not allowed with credentialed requests")
        try:
            parsed = urlsplit(origin)
            port = parsed.port
        except ValueError as exc:
            raise ValueError(f"Invalid CORS origin: {origin}") from exc
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"CORS origin must be an http(s) origin: {origin}")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError(f"CORS origin must not contain credentials: {origin}")
        if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            raise ValueError(f"CORS origin must not include a path, query, or fragment: {origin}")
        host = parsed.hostname or ""
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        canonical_netloc = f"{host}:{port}" if port is not None else host
        canonical = f"{parsed.scheme.lower()}://{canonical_netloc}"
        if canonical not in seen:
            seen.add(canonical)
            origins.append(canonical)
    return origins


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    database_url: str = "postgresql+psycopg://workplace:workplace@127.0.0.1:55432/workplace"
    cors_origins: str = DEFAULT_CORS_ORIGINS
    llm_api_key: str = ""
    groq_api_key: str = ""
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "openai/gpt-oss-20b"
    github_token: str = ""
    github_webhook_secret: str = ""
    # GitHub App: sign-in (client id and secret) and repository creation (app id, key, installation).
    github_app_client_id: str = ""
    github_app_client_secret: str = ""
    github_app_id: str = ""
    github_app_private_key: str = ""
    github_app_installation_id: str = ""
    github_learner_org: str = ""
    github_oauth_redirect_uri: str = "http://localhost:5173/api/auth/github/callback"
    frontend_url: str = "http://localhost:5173"
    qa_image: str = ""
    qa_allowed_repositories: str = ""
    submission_storage_dir: str = "artifacts/submissions"
    db_pool_size: int = Field(default=5, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1, le=300)
    max_pdf_size_bytes: int = 10_485_760
    max_text_submission_length: int = 200_000
    # QA asks about the code, then the learner discusses it with the senior, before the verdict.
    interactive_review: bool = True

    @field_validator("submission_storage_dir")
    @classmethod
    def validate_submission_storage_dir(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("SUBMISSION_STORAGE_DIR must not be empty")
        return value.strip()

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value: str) -> str:
        return normalize_database_url(value)

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        return ",".join(parse_cors_origins(value))

    @property
    def cors_origin_list(self) -> list[str]:
        return parse_cors_origins(self.cors_origins)

    @model_validator(mode="after")
    def resolve_llm_api_key(self):
        if not self.llm_api_key:
            self.llm_api_key = self.groq_api_key or os.getenv("GROQ_API_KEY", "")
        return self


@lru_cache
def settings():
    return Settings()
