from functools import lru_cache
import os
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://workplace:workplace@127.0.0.1:55432/workplace"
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
    max_pdf_size_bytes: int = 10_485_760
    max_text_submission_length: int = 200_000
    # QA asks about the code, then the learner discusses it with the senior, before the verdict.
    interactive_review: bool = True

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value):
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("PostgreSQL with psycopg is required")
        return value

    @model_validator(mode="after")
    def resolve_llm_api_key(self):
        if not self.llm_api_key:
            self.llm_api_key = self.groq_api_key or os.getenv("GROQ_API_KEY", "")
        return self


@lru_cache
def settings():
    return Settings()
