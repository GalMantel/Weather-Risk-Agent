"""Application settings, read from environment / .env. No secrets in code."""
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo-root .env (works when launched from backend/), then ./.env (e.g. in Docker).
_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(_ROOT_ENV, ".env"), extra="ignore")

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, dotenv_settings,
                                   file_secret_settings):
        # .env beats stray shell/OS environment variables (e.g. a global OPENAI_MODEL); real
        # environment variables still apply when there is no .env (Docker, hosted deploys).
        return init_settings, dotenv_settings, env_settings, file_secret_settings

    database_url: str = "sqlite:///./weather_risk.db"

    llm_primary: str = "anthropic"
    llm_fallback: str = "openai"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    anthropic_fallback_model: str = "claude-haiku-5-5"  # cheaper Claude tried before OpenAI; "" = off
    openai_model: str = "gpt-4o"
    # Per-provider sampling temperature. None = don't send it (some models reject the parameter);
    # if a configured value is rejected the provider drops it and retries once.
    anthropic_temperature: float | None = None
    openai_temperature: float | None = None
    llm_timeout_s: float = 45
    llm_max_retries: int = 2

    @field_validator("anthropic_temperature", "openai_temperature", mode="before")
    @classmethod
    def _blank_temperature_is_none(cls, v):
        return None if v in ("", None) else v

    @field_validator("openai_model")
    @classmethod
    def _openai_model_lowercase(cls, v: str) -> str:
        # OpenAI model ids are case-sensitive and lowercase ("GPT-5.1" is a 404, "gpt-5.1" is not).
        return v.strip().lower()

    # "dev" (default) only warns about default secrets; "prod" refuses to start with them.
    app_env: str = "dev"
    # Per-user cap on POST /api/chat per minute (each call costs LLM tokens). 0 = off.
    chat_rate_limit_per_min: int = 20

    # Fetch the 10-year history for every hub in the background at startup, so the first
    # analyst question is not a cold multi-minute download. Safe to leave on (it is cached).
    prewarm_on_start: bool = False

    nws_user_agent: str = "weather-risk-agent (contact: set-me@example.com)"

    alert_threshold: float = 5.0
    alert_webhook_url: str = ""
    # Minimum hours between alerts for the same hub+hazard (stops flapping at a band boundary).
    alert_cooldown_h: float = 6.0
    webhook_secret: str = "change-me"
    scheduler_enabled: bool = True
    schedule_cron_hour_utc: int = 6
    agent_deadline_s: float = 120

    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    # --- Auth (POC: two demo accounts, HMAC-signed bearer tokens) ---
    auth_secret: str = "change-me-auth"
    auth_token_ttl_h: float = 12
    demo_user: str = "analyst"
    demo_user_password: str = "analyst123"
    admin_user: str = "admin"
    admin_password: str = "admin123"

    # --- FinOps ---
    # Optional JSON override of the per-model price table:
    # {"claude-sonnet-5-5": [2.0, 10.0], ...}  ($ per 1M input, output tokens)
    model_pricing_json: str = ""

    def insecure_defaults(self) -> list[str]:
        """Names of settings still at their documented demo values."""
        d = type(self).model_fields
        return [n for n in ("auth_secret", "webhook_secret", "demo_user_password", "admin_password")
                if getattr(self, n) == d[n].default]


@lru_cache
def get_settings() -> Settings:
    return Settings()
