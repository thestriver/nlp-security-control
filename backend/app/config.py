import logging

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"       # set to "console" for local dev
    DEFAULT_ARM_MODE: str = "away"
    APP_VERSION: str = "1.0.0"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("LOG_LEVEL")
    @classmethod
    def log_level_known(cls, v: str) -> str:
        name = v.upper()
        if name not in logging.getLevelNamesMapping():
            allowed = ", ".join(sorted(logging.getLevelNamesMapping()))
            raise ValueError(f"LOG_LEVEL must be one of: {allowed}")
        return name

    @field_validator("LOG_FORMAT")
    @classmethod
    def log_format_allowed(cls, v: str) -> str:
        low = v.lower()
        if low not in ("json", "console"):
            raise ValueError("LOG_FORMAT must be 'json' or 'console'")
        return low

    @field_validator("DEFAULT_ARM_MODE")
    @classmethod
    def default_arm_mode_allowed(cls, v: str) -> str:
        if v not in ("away", "home", "stay"):
            raise ValueError("DEFAULT_ARM_MODE must be 'away', 'home', or 'stay'")
        return v


settings = Settings()
