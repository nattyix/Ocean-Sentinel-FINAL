"""Application configuration.

Settings are loaded from environment variables (and a local .env file
in development) via pydantic-settings, giving typed, validated access
to configuration everywhere else in the app instead of scattered
os.environ calls.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings.

    Values are read from the environment, falling back to the
    defaults below for local development.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- General ---
    project_name: str = "Ocean Sentinel"
    environment: Literal["development", "staging", "production", "test"] = "development"
    api_v1_prefix: str = "/api/v1"
    debug: bool = True

    # --- CORS ---
    cors_allow_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ]
    )

    # --- Database ---
    postgres_user: str = "ocean_sentinel"
    postgres_password: str = "ocean_sentinel"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "ocean_sentinel"

    # --- Redis (configuration only in Sprint 1; no live usage yet) ---
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    # --- Hardware integration (Sprint 6 physical vessel prototype) ---
    # Device considered "online" while heartbeats arrive within this window.
    # ESP32 transmits telemetry every 2 s; timeout = 2.5× interval so a
    # disconnected link is detected within ~5 s without false positives.
    hardware_online_timeout_s: int = 5
    # Device the fusion pipeline dispatches alert commands to by default.
    default_hardware_device_id: str = "esp32-001"

    # --- Telemetry-triggered inference (telemetry -> fusion worker) ---
    # Closes the loop between the physical vessel and the AI pipeline:
    # POST /fusion/predict is pull-based, so nothing ran inference when new
    # telemetry arrived. With this enabled the worker runs the existing fusion
    # service on features derived from real packets and persists the result.
    # It deliberately does NOT dispatch hardware commands.
    auto_inference_enabled: bool = True
    # How often the worker looks for newly persisted telemetry.
    auto_inference_poll_interval_s: float = 5.0
    # Minimum spacing between two telemetry-triggered inference runs. The
    # ESP32 posts every 2 s while a run takes far longer than that, so this
    # coalesces bursts instead of trying to keep up one-for-one.
    auto_inference_min_interval_s: int = 60
    # Silence after which the worker stops inferring for a device. Deliberately
    # NOT hardware_online_timeout_s: that 5 s value drives the UI's online/offline
    # badge, and gating inference on it would skip a healthy-but-jittery link
    # (the ESP32 publishes every 2 s, so 5 s is only ~2 missed packets of margin).
    # 15 s tolerates jitter while still refusing to infer on a device that has
    # actually gone away.
    auto_inference_stale_after_s: float = 15.0

    # --- Logging ---
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @property
    def database_url(self) -> str:
        dsn = PostgresDsn.build(
            scheme="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            path=self.postgres_db,
        )
        return str(dsn)

    @property
    def redis_url(self) -> str:
        dsn = RedisDsn.build(
            scheme="redis",
            host=self.redis_host,
            port=self.redis_port,
            path=str(self.redis_db),
        )
        return str(dsn)


@lru_cache
def get_settings() -> Settings:
    """Cached settings accessor — read the environment once per process."""
    return Settings()
