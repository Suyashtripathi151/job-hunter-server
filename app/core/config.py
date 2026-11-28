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

    # "production" turns on startup safety checks (see validate_for_
    # production below) and hides the interactive API docs.
    # docker-compose.yml sets this; local dev leaves the default.
    environment: str = "development"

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


    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"


# Placeholder values shipped in code/.env.example. Anyone who knows the
# signing key can mint an admin JWT, so production refuses to start
# with one of these (or anything too short to resist brute force).
_PLACEHOLDER_SECRETS = {"dev-secret-change-me", "change-me", "changeme", "secret", ""}
MIN_JWT_SECRET_LENGTH = 32


def validate_for_production(s: Settings) -> None:
    """Raise at startup on configuration that is only safe in dev."""
    if not s.is_production:
        return
    if s.jwt_secret in _PLACEHOLDER_SECRETS or len(s.jwt_secret) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            "JWT_SECRET is unset, a placeholder, or shorter than "
            f"{MIN_JWT_SECRET_LENGTH} chars. Generate one with: "
            'python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )


settings = Settings()
