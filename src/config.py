"""Application configuration settings using pydantic-settings."""

from pathlib import Path
from urllib.parse import urlsplit
from typing import Literal, Optional
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.env_files import dotenv_enabled


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env" if dotenv_enabled() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Session defaults
    # Legacy settings accepted for compatibility; not used for service coverage.
    # Reference coordinate: https://en.wikipedia.org/wiki/National_Assembly_Building_of_Vietnam
    SERVICE_CENTER_LAT: float = Field(default=21.03722, ge=-90, le=90)
    SERVICE_CENTER_LNG: float = Field(default=105.83750, ge=-180, le=180)
    SERVICE_RADIUS_METERS: int = Field(default=100000, gt=0, le=100000)
    # PR-08C/08D (Q1): address search is nationwide. SERVICE_AREA_MODE=pilot limits booking acceptance to
    # SERVICE_AREA_PROVINCES (comma-separated, required, every name must be a known province). The default
    # "nationwide" keeps main's behavior and must not be combined with a province list.
    # PR-08E: unset (None) behaves as nationwide for local development only; every non-local APP_ENV
    # (production, and staging which runs with APP_ENV=production) must declare the mode explicitly.
    SERVICE_AREA_MODE: Optional[Literal['nationwide', 'pilot']] = None
    SERVICE_AREA_PROVINCES: str = Field(default="")
    ANSWER_WAIT_SECONDS: float = Field(default=10.0, gt=0)
    MAX_CONCURRENT_USERS: int = Field(default=4, ge=1, le=4)
    ADMISSION_DB_PATH: str = Field(default="data/admission.sqlite3")
    SESSION_TIMEZONE: str = Field(default="Asia/Ho_Chi_Minh")

    # Map settings
    MAP_MODE: Literal["mock", "live"] = Field(default="mock")  # "mock" | "live"
    VIETMAP_API_KEY: Optional[str] = Field(default=None)
    MAP_TIMEOUT_SECONDS: float = Field(default=5.0, gt=0, le=30)
    MAP_CACHE_TTL_SECONDS: float = Field(default=300.0, ge=0, le=3600)
    GEO_DATA_PATH: str = Field(default="data/snapshot_places.json")
    # PR-06: verify provider candidates against the customer's words; False restores provider-order selection.
    ADDRESS_VERIFICATION_ENABLED: bool = Field(default=False)
    ADDRESS_NAME_MATCH_MIN: float = Field(default=0.5, ge=0, le=1)
    ADDRESS_AMBIGUITY_MARGIN: float = Field(default=0.15, ge=0, le=1)
    ADDRESS_MAX_CLARIFY_ROUNDS: int = Field(default=3, ge=1, le=10)
    MAP_PARALLEL_ENABLED: bool = False  # Enable after live latency acceptance.
    MAP_SINGLEFLIGHT_ENABLED: bool = True
    STT_ALIAS_ENABLED: bool = False  # Enable after live acceptance.
    ADDRESSBRIDGE_MODE: Literal["off", "shadow", "on"] = "off"
    OUTING_ENABLED: bool = False  # Enable after live acceptance.
    VOICE_FINAL_INTERRUPTION_ENABLED: bool = True
    NATURAL_SPEECH_ENABLED: bool = True

    # LLM settings
    LLM_MODE: Literal["mock", "gemini", "groq", "cerebras"] = Field(default="mock")
    LLM_MODEL: Optional[str] = Field(default=None)
    GEMINI_API_KEY: Optional[str] = Field(default=None)
    GEMINI_MODEL: str = Field(default="gemini-3.5-flash-lite")
    GROQ_API_KEY: Optional[str] = Field(default=None)
    GROQ_MODEL: str = Field(default="qwen/qwen3.8-27b")
    CEREBRAS_API_KEY: Optional[str] = Field(default=None)
    CEREBRAS_MODEL: str = Field(default="qwen-3.8-27b")
    LLM_TIMEOUT_SECONDS: float = Field(default=20.0, gt=0, le=120)
    LLM_MAX_RETRIES: int = Field(default=0, ge=0, le=2)
    LLM_FAST_PATH_ENABLED: bool = Field(default=True)
    # New sessions only; rollout requires semantic and audio acceptance.
    NLU_ENGINE: Literal['legacy', 'model_v2'] = 'legacy'
    GEMINI_THINKING_BUDGET: Optional[int] = Field(default=None, ge=0)

    # Voice tuning: short confirmations vs addresses with natural pauses.
    VOICE_SHORT_ENDPOINT_SECONDS: float = Field(default=0.35, ge=0.2, le=1.0)
    VOICE_ADDRESS_ENDPOINT_SECONDS: float = Field(default=0.65, ge=0.3, le=1.5)
    VOICE_STT_SILENCE_MS: int = Field(default=650, ge=200, le=1000)
    VOICE_VAD_SILENCE_SECONDS: float = Field(default=0.55, ge=0.2, le=1.0)
    VOICE_FILLER_DELAY_SECONDS: float = Field(default=0.65, ge=0.1, le=5)
    VOICE_DUCK_SECONDS: float = Field(default=0.2, ge=0.05, le=1)
    VOICE_PAUSE_SECONDS: float = Field(default=0.5, ge=0.2, le=2)
    VOICE_RECOVERY_SECONDS: float = Field(default=0.9, ge=0.3, le=3)
    VOICE_STT_FINAL_TIMEOUT_SECONDS: float = Field(default=3, gt=0)
    VOICE_STT_PROGRESS_TIMEOUT_SECONDS: float = Field(default=10, gt=0)
    VOICE_CORE_TIMEOUT_SECONDS: float = Field(default=8, gt=0)
    VOICE_AUDIO_TIMEOUT_SECONDS: float = Field(default=12, gt=0)
    VOICE_CLOSE_TIMEOUT_SECONDS: float = Field(default=10, gt=0)
    VOICE_MAX_CALL_DURATION_SECONDS: float = Field(default=900, ge=30, le=7200)
    VOICE_MAX_LLM_REQUESTS_PER_SESSION: int = Field(default=24, ge=1, le=500)
    VOICE_MAX_TTS_REQUESTS_PER_SESSION: int = Field(default=48, ge=1, le=500)
    VOICE_MAX_MAP_REQUESTS_PER_SESSION: int = Field(default=18, ge=1, le=500)
    VOICE_TTS_PREWARM_ENABLED: bool = False
    # PROD-03: read-only support after a committed booking, bounded by idle time, turns and the call deadline.
    VOICE_POST_BOOKING_SUPPORT_ENABLED: bool = True
    VOICE_POST_BOOKING_IDLE_SECONDS: float = Field(default=15, gt=0)
    VOICE_POST_BOOKING_MAX_TURNS: int = Field(default=4, ge=1)
    # Typing a question takes longer than saying it; still bounded by the call deadline.
    VOICE_POST_BOOKING_TEXT_IDLE_SECONDS: float = Field(default=60, gt=0)
    TTS_CACHE_TTL_SECONDS: float = Field(default=3600, ge=0, le=86400)
    # BE-01: voice observability store (names + numbers only, separate SQLite file). Off unless explicitly enabled.
    VOICE_METRICS_ENABLED: bool = Field(default=False)
    VOICE_METRICS_PATH: str = Field(default="data/voice_metrics.sqlite3")

    # Passenger limits for the demo fleet; adjust for the actual fleet.
    MAX_PASSENGERS_XE_MAY: int = Field(default=1, ge=1)
    MAX_PASSENGERS_OTO_4_CHO: int = Field(default=4, ge=1)
    MAX_PASSENGERS_OTO_7_CHO: int = Field(default=7, ge=1)

    # RAG / Embedding settings
    RAG_ENABLED: bool = Field(default=False)
    RAG_SERVICE_URL: str = ''
    RAG_SOURCE_PATH: str = 'data/rag/policy_faqs.json'
    RAG_RELOAD_INTERVAL_SECONDS: float = Field(default=2, gt=0)
    RAG_REQUEST_TIMEOUT_SECONDS: float = Field(default=5, gt=0)
    EMBEDDING_PROVIDER: Optional[str] = Field(default="onnx")
    EMBEDDING_MODEL: Optional[str] = Field(default="all-MiniLM-L6-v2")
    EMBEDDING_DIMENSIONS: Optional[int] = Field(default=384)

    # Storage paths
    PERSISTENT_DB_PATH: str = Field(default="data/parrotgo.db")
    CHROMA_DATA_DIR: str = Field(default="data/chroma_data")

    # Debug mode
    DEBUG: bool = Field(default=False)
    DASHBOARD_ENABLED: bool = False
    DASHBOARD_MODE: Literal['live', 'demo'] = 'live'
    APP_ENV: Literal['local', 'production'] = 'local'
    DASHBOARD_ORIGIN: str = 'http://127.0.0.1:8000'
    CUSTOMER_ORIGIN: str = 'http://127.0.0.1:8000'
    DASHBOARD_ALLOWED_EMAILS: str = ''
    GOOGLE_CLIENT_ID: str = ''
    GOOGLE_CLIENT_SECRET: str = ''
    REDIS_URL: str = 'redis://127.0.0.1:6379/0'
    HOLD_MUSIC_PATH: str = ''
    CUSTOMER_AUTH_ENABLED: bool = False
    # AUTH-01: customers may start a voice call without the contact form. Operators keep Google OAuth.
    CUSTOMER_GUEST_CALLING_ENABLED: bool = False
    # LOC-01: bilingual speech is off until live acceptance; text-level English works regardless.
    VOICE_BILINGUAL_STT_ENABLED: bool = False
    VOICE_TTS_VOICE_VI: str = "vi-VN-HoaiMyNeural"
    VOICE_TTS_VOICE_EN: str = ""
    GUEST_CALLS_PER_IP: int = Field(default=6, ge=1, le=100)        # per GUEST_LIMIT_WINDOW_SECONDS per client IP
    GUEST_CALLS_GLOBAL: int = Field(default=120, ge=1, le=10000)   # all guests per window: provider-cost ceiling
    GUEST_LIMIT_WINDOW_SECONDS: int = Field(default=600, ge=60, le=86400)
    # Forwarded headers are accepted only from explicitly trusted direct peers.
    TRUSTED_PROXY_NETWORKS: str = ''
    # Deprecated compatibility setting; customer profiles are unlimited.
    CUSTOMER_ACCOUNT_LIMIT: int = Field(default=0, ge=0)

    @field_validator("DEBUG", mode="before")
    @classmethod
    def normalize_debug_mode(cls, value):
        # Some launchers export DEBUG=release/debug rather than a boolean.
        if isinstance(value, str) and value.lower() in {"release", "debug"}:
            return value.lower() == "debug"
        return value

    @model_validator(mode="after")
    def auto_enable_live_mode_if_keys_present(self) -> "Settings":
        if self.DASHBOARD_ENABLED and self.DASHBOARD_MODE == 'demo':
            origin = urlsplit(self.DASHBOARD_ORIGIN)
            if self.APP_ENV != 'local' or origin.scheme != 'http' or origin.hostname not in ('127.0.0.1','localhost') or origin.path or origin.query or origin.fragment or origin.username:
                raise ValueError('Dashboard demo requires local loopback origin')
            if not Path(self.PERSISTENT_DB_PATH).resolve().is_relative_to((Path.cwd()/'.tmp').resolve()):
                raise ValueError('Dashboard demo database must be inside .tmp')
        customer_gate = self.CUSTOMER_AUTH_ENABLED or self.CUSTOMER_GUEST_CALLING_ENABLED
        if self.APP_ENV == 'production' and (not self.DASHBOARD_ENABLED or not customer_gate):
            raise ValueError('Production requires dashboard persistence and customer contact authentication or guest calling')
        if self.DASHBOARD_ENABLED and self.APP_ENV == 'production':
            emails = [e.strip().lower() for e in self.DASHBOARD_ALLOWED_EMAILS.split(',') if e.strip()]
            if len(emails) != 4 or len(set(emails)) != 4 or any('@' not in e for e in emails):
                raise ValueError('Production dashboard requires exactly four distinct Google emails')
            if self.DASHBOARD_MODE != 'live' or not customer_gate:
                raise ValueError('Production dashboard requires live mode and customer contact authentication or guest calling')
            if not self.GOOGLE_CLIENT_ID or not self.GOOGLE_CLIENT_SECRET:
                raise ValueError('Production requires Google OAuth credentials')
            if self.DEBUG:
                raise ValueError('Production must disable DEBUG to avoid logging customer data')
            if not self.DASHBOARD_ORIGIN.startswith('https://') or not self.CUSTOMER_ORIGIN.startswith('https://'):
                raise ValueError('Production dashboard requires HTTPS origins')
        if self.CUSTOMER_AUTH_ENABLED and not self.DASHBOARD_ENABLED:
            raise ValueError('Customer authentication requires dashboard persistence')
        if self.CUSTOMER_GUEST_CALLING_ENABLED and not self.DASHBOARD_ENABLED:
            raise ValueError('Guest calling requires dashboard persistence (call-scoped ownership)')
        # Propagate LLM_MODEL override if set
        if self.LLM_MODEL:
            if "GROQ_MODEL" not in self.model_fields_set:
                self.GROQ_MODEL = self.LLM_MODEL
            if "GEMINI_MODEL" not in self.model_fields_set:
                self.GEMINI_MODEL = self.LLM_MODEL
            if "CEREBRAS_MODEL" not in self.model_fields_set:
                self.CEREBRAS_MODEL = self.LLM_MODEL
        # Auto-enable live Vietmap when API key is present unless explicitly set to mock in env
        if self.VIETMAP_API_KEY and self.MAP_MODE == "mock" and "MAP_MODE" not in self.model_fields_set:
            self.MAP_MODE = "live"
        # Auto-enable live LLM (Gemini or Groq) when API key is present unless explicitly set to mock in env
        if self.LLM_MODE == "mock" and "LLM_MODE" not in self.model_fields_set:
            if self.GEMINI_API_KEY:
                self.LLM_MODE = "gemini"
            elif self.GROQ_API_KEY:
                self.LLM_MODE = "groq"
            elif self.CEREBRAS_API_KEY:
                self.LLM_MODE = "cerebras"
        # PR-08D/08E: booking scope, checked after the production checks above.
        from src.services.admin_normalizer import parse_service_area
        valid, unknown = parse_service_area(self.SERVICE_AREA_PROVINCES)
        if self.SERVICE_AREA_MODE == 'pilot' and (unknown or not valid):
            raise ValueError('SERVICE_AREA_MODE=pilot requires SERVICE_AREA_PROVINCES with only known provinces')
        if self.SERVICE_AREA_MODE != 'pilot' and self.SERVICE_AREA_PROVINCES.strip():
            raise ValueError('SERVICE_AREA_PROVINCES is only valid with SERVICE_AREA_MODE=pilot')
        if self.SERVICE_AREA_MODE is None and self.APP_ENV != 'local':
            raise ValueError('SERVICE_AREA_MODE must be declared (nationwide or pilot) outside local development')
        if self.SERVICE_AREA_MODE == 'pilot' and not self.ADDRESS_VERIFICATION_ENABLED:
            # A pilot books only verified addresses; without verification nothing can be proven.
            raise ValueError('SERVICE_AREA_MODE=pilot requires ADDRESS_VERIFICATION_ENABLED=true')
        return self

    def get_db_path(self, base_dir: Optional[Path] = None) -> Path:
        p = Path(self.PERSISTENT_DB_PATH)
        if p.is_absolute():
            return p
        base = base_dir or Path.cwd()
        return (base / p).resolve()

    def get_chroma_dir(self, base_dir: Optional[Path] = None) -> Path:
        p = Path(self.CHROMA_DATA_DIR)
        if p.is_absolute():
            return p
        base = base_dir or Path.cwd()
        return (base / p).resolve()


settings = Settings()
