import json
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8001

    # Max cards per export: each card is a sequential network call to gTTS.
    # Reinforces Django's validation (defense in depth).
    max_cards_per_export: int = 100
    audio_output_dir: str = "/data/anki_audio"

    # Service JWT — authenticates Django -> document-generator calls.
    # `service_jwt_keys` is the SAME `{kid: secret}` map configured on the
    # Django side (`SERVICE_JWT_KEYS`). Verification is always local (no call
    # back to Django) and accepts any `kid` in this map, not only the newest
    # one (enables zero-downtime key rotation).
    service_jwt_keys_raw: str = Field(default="{}", alias="SERVICE_JWT_KEYS")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        env_prefix="",
    )

    @property
    def service_jwt_keys(self) -> dict[str, str]:
        return json.loads(self.service_jwt_keys_raw)


@lru_cache()
def get_settings() -> Settings:
    return Settings()
