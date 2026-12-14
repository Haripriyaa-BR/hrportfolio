"""Application settings. Everything comes from environment variables.

The app refuses to start if required secrets are missing, too short, or still
set to the placeholder values from .env.example.
"""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_MARKERS = ("change", "placeholder", "example", "your-")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str
    redis_url: str
    secret_key: str

    # Comma separated list of origins allowed to make state-changing requests.
    allowed_origins: str = "http://localhost,http://127.0.0.1"
    # True when the browser reaches the site over HTTPS (tunnel / reverse proxy TLS).
    cookie_secure: bool = False
    # Only true when the app sits behind OUR edge proxy, which overwrites X-Client-IP.
    trust_proxy_headers: bool = False
    enable_docs: bool = False

    session_absolute_hours: int = 168
    session_idle_hours: int = 24

    upload_dir: str = "/data/uploads"
    upload_max_bytes: int = 2 * 1024 * 1024
    upload_max_files_per_user: int = 10

    # Redis rate limits: (limit, window seconds)
    rl_login_ip_limit: int = 10
    rl_login_ip_window: int = 60
    rl_login_ident_limit: int = 5
    rl_login_ident_window: int = 900
    rl_signup_ip_limit: int = 10
    rl_signup_ip_window: int = 3600
    rl_user_limit: int = 60
    rl_user_window: int = 60

    db_pool_size: int = 5
    db_max_overflow: int = 5

    @field_validator("secret_key")
    @classmethod
    def _check_secret(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        if any(m in v.lower() for m in _PLACEHOLDER_MARKERS):
            raise ValueError("SECRET_KEY still looks like a placeholder; generate a real one")
        return v

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def session_cookie(self) -> str:
        return "__Host-sid" if self.cookie_secure else "sid"

    @property
    def csrf_cookie(self) -> str:
        return "__Host-csrf" if self.cookie_secure else "csrf"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
