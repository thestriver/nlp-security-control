from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, model_validator


def _default_arm_mode_from_settings() -> str:
    from .config import settings

    return settings.DEFAULT_ARM_MODE


# ── Request models ────────────────────────────────────────────────────────────

class ArmRequest(BaseModel):
    mode: str = Field(default_factory=_default_arm_mode_from_settings)

    @model_validator(mode="after")
    def validate_mode(self) -> "ArmRequest":
        if self.mode not in ("away", "home", "stay"):
            raise ValueError("mode must be 'away', 'home', or 'stay'")
        return self


class DisarmRequest(BaseModel):
    pass


class AddUserRequest(BaseModel):
    name: str
    pin: str
    start_time: datetime | None = None
    end_time: datetime | None = None
    permissions: list[str] = Field(default_factory=lambda: ["arm", "disarm"])

    @model_validator(mode="after")
    def validate_fields(self) -> "AddUserRequest":
        if not self.name.strip():
            raise ValueError("name cannot be empty")
        if not self.pin.strip() or not self.pin.isdigit():
            raise ValueError("pin must be a numeric string")
        return self


class RemoveUserRequest(BaseModel):
    name: str | None = None
    pin: str | None = None

    @model_validator(mode="after")
    def require_at_least_one(self) -> "RemoveUserRequest":
        if not self.name and not self.pin:
            raise ValueError("provide either name or pin to identify user")
        return self


# ── Domain model ──────────────────────────────────────────────────────────────

class User(BaseModel):
    name: str
    pin: str = Field(exclude=True)
    masked_pin: str = ""
    permissions: list[str] = Field(default_factory=lambda: ["arm", "disarm"])
    start_time: datetime | None = None
    end_time: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def mask_pin(self) -> "User":
        self.masked_pin = self.pin[:1] + "***" if self.pin else "****"
        return self


# ── NL models ─────────────────────────────────────────────────────────────────

class NLRequest(BaseModel):
    text: str

    @model_validator(mode="after")
    def validate_text(self) -> "NLRequest":
        if not self.text.strip():
            raise ValueError("text cannot be empty")
        return self


class NLResponse(BaseModel):
    original_text: str
    intent: str
    entities: dict[str, Any]
    api_call: str | None
    api_response: dict[str, Any]
    correlation_id: str


# ── Health model ──────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    version: str
    uptime_seconds: float


# ── Error model ───────────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
    correlation_id: str
