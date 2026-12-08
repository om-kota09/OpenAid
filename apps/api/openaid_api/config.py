"""Runtime configuration and startup guards.

Three modes (see docs/DECISIONS.md D-003):
  demo         synthetic fixtures only, UI shows a persistent demo label
  development  real local database, optional integrations, never public
  production   refuses fixtures, fake auth, wildcard CORS and missing secrets
"""

from enum import StrEnum
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEV_AUTH_ISSUER = "openaid-dev-auth"
DEV_AUTH_AUDIENCE = "authenticated"


class Mode(StrEnum):
    demo = "demo"
    development = "development"
    production = "production"


class ConfigError(RuntimeError):
    """Raised when the configuration is unsafe for the selected mode."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OPENAID_", env_file=".env", extra="ignore")

    mode: Mode = Mode.demo
    database_url: str = "postgresql+psycopg://openaid@localhost:5432/openaid"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    # Which datasets the public directory may show. Production may only show "real".
    visible_datasets: Annotated[list[str], NoDecode] = ["demo"]
    page_size_max: int = 50
    # Salt for hashing client addresses in rate-limit keys. Must be set in production.
    rate_limit_salt: str = "dev-only-salt"
    # Number of trusted reverse proxies in front of the API (0 = use the socket address).
    trusted_proxy_hops: int = 0
    search_rate_per_minute: int = 60
    # Identity provider (e.g. Supabase Auth). Accounts are disabled unless all three are set.
    auth_jwks_url: str | None = None
    auth_issuer: str | None = None
    auth_audience: str | None = None
    auth_algorithms: Annotated[list[str], NoDecode] = ["RS256", "ES256"]
    # What the browser signs in against: the Supabase Auth base URL (defaults to the issuer,
    # which for Supabase is https://<project>.supabase.co/auth/v1) and its public anon key.
    auth_public_url: str | None = None
    auth_public_key: str | None = None
    # Local stand-in for the identity provider (development mode only, D-030): speaks the
    # Supabase Auth password grant, signs with a per-process key, and accepts any email with
    # this shared password. Roles are still granted only through `cli grant-role`.
    dev_auth_enabled: bool = False
    dev_auth_password: str | None = None
    correction_rate_per_hour: int = 5
    # Assistant. "extractive" is the deterministic local provider; "none" turns answers off
    # (search keeps working). "openai_compatible" calls a chat-completions API such as Groq
    # (D-033); its output goes through the same validation as every provider.
    assistant_provider: Literal["extractive", "openai_compatible", "none"] = "extractive"
    assistant_api_base: str = "https://api.groq.com/openai/v1"
    assistant_model: str | None = None
    assistant_api_key: SecretStr | None = None
    # Named to users on the Ask page, because their question is sent there.
    assistant_provider_label: str = "Groq"
    assistant_timeout_seconds: float = 15.0
    # Sent to reasoning models that accept it (Groq gpt-oss: low, medium, high).
    assistant_reasoning_effort: Literal["low", "medium", "high"] | None = None
    assistant_rate_per_minute: int = 10
    # Daily caps for billable providers, enforced before each call.
    assistant_daily_call_limit: int = 500
    assistant_daily_token_limit: int = 200_000
    # Document explainer. Off by default; production refuses to turn it
    # on until isolation, private storage, ownership and deletion are verified (D-025).
    documents_enabled: bool = False
    documents_storage_dir: str = "var/documents"
    documents_max_bytes: int = 10 * 1024 * 1024
    documents_max_pages: int = 20
    documents_max_pixels: int = 40_000_000
    documents_retention_hours: int = 24
    documents_daily_per_user: int = 10
    documents_parse_timeout_seconds: int = 30
    documents_parse_memory_mb: int = 512
    # Tesseract languages for images ("eng+spa"). OCR runs only when this is set and the
    # tesseract binary is installed; otherwise images fail with ocr_unavailable.
    documents_ocr_languages: str | None = "eng+spa"
    # Text and WhatsApp access through Twilio (D-039). Off unless the auth token and the exact
    # public webhook URL are set: every request must carry Twilio's signature for that URL.
    texting_enabled: bool = False
    twilio_auth_token: str | None = None
    texting_webhook_url: str | None = None
    texting_rate_per_hour: int = 20
    # Public web address used for links in text replies, e.g. https://openaid.example.org.
    public_site_url: str | None = None

    @property
    def auth_configured(self) -> bool:
        if self.dev_auth_enabled:
            return True
        return bool(self.auth_jwks_url and self.auth_issuer and self.auth_audience)

    @property
    def token_issuer(self) -> str | None:
        return DEV_AUTH_ISSUER if self.dev_auth_enabled else self.auth_issuer

    @property
    def token_audience(self) -> str | None:
        return DEV_AUTH_AUDIENCE if self.dev_auth_enabled else self.auth_audience

    @property
    def browser_auth_url(self) -> str | None:
        """Where the web app sends sign-in requests; relative URLs go through its /api proxy."""
        if self.dev_auth_enabled:
            return "/api/dev-auth/auth/v1"
        if not self.auth_configured:
            return None
        return self.auth_public_url or self.auth_issuer

    @field_validator("cors_origins", "visible_datasets", "auth_algorithms", mode="before")
    @classmethod
    def _split_csv(cls, v: object) -> object:
        if isinstance(v, str):
            return [part.strip() for part in v.split(",") if part.strip()]
        return v

    def validate_for_mode(self) -> None:
        if self.mode is Mode.production:
            problems: list[str] = []
            if set(self.visible_datasets) != {"real"}:
                problems.append("production may only show the 'real' dataset")
            if any(o == "*" or not o.startswith("https://") for o in self.cors_origins):
                problems.append("production CORS origins must be explicit https origins")
            if self.rate_limit_salt == "dev-only-salt" or len(self.rate_limit_salt) < 16:
                problems.append("production needs a unique OPENAID_RATE_LIMIT_SALT (16+ chars)")
            if self.auth_jwks_url and not self.auth_jwks_url.startswith("https://"):
                problems.append("production auth_jwks_url must use https")
            if any(a.upper().startswith("HS") or a.lower() == "none" for a in self.auth_algorithms):
                problems.append("production auth must use asymmetric signing algorithms")
            if "localhost" in self.database_url:
                problems.append("production database_url points at localhost")
            if self.documents_enabled:
                problems.append(
                    "document upload stays off in production until processing isolation, "
                    "private storage and deletion are verified (docs/DECISIONS.md D-025)"
                )
            if problems:
                raise ConfigError("Unsafe production configuration: " + "; ".join(problems))
        if self.dev_auth_enabled:
            if self.mode is not Mode.development:
                raise ConfigError("dev_auth_enabled is only allowed in development mode")
            if not self.dev_auth_password or len(self.dev_auth_password) < 12:
                raise ConfigError("dev_auth_enabled needs OPENAID_DEV_AUTH_PASSWORD (12+ chars)")
        if self.texting_enabled:
            if not self.twilio_auth_token or len(self.twilio_auth_token) < 16:
                raise ConfigError("texting_enabled needs OPENAID_TWILIO_AUTH_TOKEN")
            url = self.texting_webhook_url or ""
            if not url.startswith("https://"):
                raise ConfigError(
                    "texting_enabled needs OPENAID_TEXTING_WEBHOOK_URL, the exact https URL "
                    "Twilio posts to"
                )
        if self.mode is Mode.production and self.public_site_url:
            if not self.public_site_url.startswith("https://"):
                raise ConfigError("production public_site_url must use https")
        if self.assistant_provider == "openai_compatible":
            if not self.assistant_model or not self.assistant_api_key:
                raise ConfigError("openai_compatible needs OPENAID_ASSISTANT_MODEL and _API_KEY")
            local = self.assistant_api_base.startswith(("http://localhost", "http://127.0.0.1"))
            if not (self.assistant_api_base.startswith("https://") or local):
                raise ConfigError("assistant_api_base must use https (or be a local server)")
        if not 1 <= self.documents_retention_hours <= 24:
            raise ConfigError("documents_retention_hours must be between 1 and 24")
        if self.mode is Mode.demo and "real" in self.visible_datasets:
            raise ConfigError("demo mode must not mix the real dataset with synthetic fixtures")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_for_mode()
    return settings
