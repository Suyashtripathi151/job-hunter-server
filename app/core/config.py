"""Server settings, all sourced from environment variables / .env.

Secrets (JWT signing key, AI provider API keys, database credentials)
live only here on the server - the desktop client never sees any of
them; it talks to this API with per-user JWTs.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./jobhunter.db"

    # Where this server listens - only takes effect when run via
    # `python -m app.main`. `python -m uvicorn app.main:app --host --port`
    # and the Dockerfile's own CMD flags override this (see README.md).
    host: str = "127.0.0.1"
    port: int = 8000

    jwt_secret: str = "dev-secret-change-me"
    access_token_ttl_minutes: int = 30
    refresh_token_ttl_days: int = 30

    # Timezone the daily/monthly quota windows are computed in. The
    # client never computes quota resets - it trusts the counts and
    # `remaining` values this server returns.
    quota_tz: str = "Asia/Kolkata"

    # AI provider selection + credentials (server-side only).
    ai_provider: str = "none"  # none | openai | claude | ollama
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-5"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3"

    # Brevo (Sendinblue) transactional email - used for the signup/
    # verification emails. Empty api key = mailer.py just logs instead
    # of sending (dev convenience, and what the auth tests rely on).
    brevo_api_key: str = ""
    brevo_sender_email: str = ""
    brevo_sender_name: str = "Job Hunter"

    # Dev convenience: create tables at startup. Production should run
    # `alembic upgrade head` instead and set this false.
    auto_create_tables: bool = True
    rate_limit_enabled: bool = True

    # Directory the /downloads static mount serves client installers
    # from (see app/main.py). Publishing a new release is just
    # overwriting the file at this path with the same filename - no
    # deploy/rebuild needed. Prod overrides this to /data/releases,
    # a read-only bind mount (see DEPLOYMENT.md).
    releases_dir: str = "./releases"

    # Directory uploaded resume files are stored under (one subfolder
    # per user_id). Prod overrides this to a persistent bind mount, same
    # as releases_dir - see DEPLOYMENT.md.
    resumes_dir: str = "./data/resumes"


settings = Settings()
