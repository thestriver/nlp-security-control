from __future__ import annotations

import time

from .models import AddUserRequest, RemoveUserRequest, User


# ── Domain exceptions ─────────────────────────────────────────────────────────

class UserAlreadyExistsError(Exception):
    pass


class UserNotFoundError(Exception):
    pass


# ── In-memory state ───────────────────────────────────────────────────────────

class SecuritySystemState:
    def __init__(self) -> None:
        self.armed: bool = False
        self.arm_mode: str | None = None
        self._started_at: float = time.monotonic()
        self.users: dict[str, User] = {}  # key: name.lower()

    def uptime_seconds(self) -> float:
        return round(time.monotonic() - self._started_at, 2)

    def arm(self, mode: str = "away") -> dict:
        self.armed = True
        self.arm_mode = mode
        return {"armed": True, "mode": mode}

    def disarm(self) -> dict:
        self.armed = False
        prev_mode = self.arm_mode
        self.arm_mode = None
        return {"armed": False, "previous_mode": prev_mode}

    def add_user(self, req: AddUserRequest) -> User:
        key = req.name.lower()
        if key in self.users:
            raise UserAlreadyExistsError(f"User '{req.name}' already exists")
        user = User(
            name=req.name,
            pin=req.pin,
            permissions=req.permissions,
            start_time=req.start_time,
            end_time=req.end_time,
        )
        self.users[key] = user
        return user

    def remove_user(self, req: RemoveUserRequest) -> dict:
        if req.name:
            key = req.name.lower()
            if key not in self.users:
                raise UserNotFoundError(f"User '{req.name}' not found")
            del self.users[key]
            return {"removed": req.name}

        # lookup by PIN
        for key, user in list(self.users.items()):
            if user.pin == req.pin:
                del self.users[key]
                return {"removed": user.name}
        raise UserNotFoundError(f"No user with that PIN found")

    def list_users(self) -> list[User]:
        return list(self.users.values())

    def get_status(self) -> dict:
        return {
            "armed": self.armed,
            "mode": self.arm_mode,
            "user_count": len(self.users),
        }


# Module-level singleton
system_state = SecuritySystemState()
