"""Unit tests for the REST API endpoints."""
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.state import system_state


@pytest.fixture(autouse=True)
def reset_state():
    """Reset system state before each test."""
    system_state.armed = False
    system_state.arm_mode = None
    system_state.users.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)


class TestHealthz:
    def test_returns_ok(self, client):
        r = client.get("/healthz")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_has_uptime(self, client):
        r = client.get("/healthz")
        assert "uptime_seconds" in r.json()

    def test_correlation_id_in_response_header(self, client):
        r = client.get("/healthz")
        assert "x-correlation-id" in r.headers

    def test_custom_correlation_id_propagated(self, client):
        r = client.get("/healthz", headers={"X-Correlation-ID": "test-abc"})
        assert r.headers["x-correlation-id"] == "test-abc"


class TestArmSystem:
    def test_arm_default_mode(self, client):
        r = client.post("/api/arm-system", json={})
        assert r.status_code == 200
        assert r.json()["armed"] is True
        assert r.json()["mode"] == "away"

    def test_arm_stay_mode(self, client):
        r = client.post("/api/arm-system", json={"mode": "stay"})
        assert r.status_code == 200
        assert r.json()["mode"] == "stay"

    def test_arm_home_mode(self, client):
        r = client.post("/api/arm-system", json={"mode": "home"})
        assert r.status_code == 200
        assert r.json()["mode"] == "home"

    def test_arm_invalid_mode(self, client):
        r = client.post("/api/arm-system", json={"mode": "invalid"})
        assert r.status_code == 422

    def test_arm_updates_state(self, client):
        client.post("/api/arm-system", json={"mode": "away"})
        assert system_state.armed is True
        assert system_state.arm_mode == "away"


class TestDisarmSystem:
    def test_disarm(self, client):
        client.post("/api/arm-system", json={"mode": "away"})
        r = client.post("/api/disarm-system")
        assert r.status_code == 200
        assert r.json()["armed"] is False

    def test_disarm_returns_previous_mode(self, client):
        client.post("/api/arm-system", json={"mode": "stay"})
        r = client.post("/api/disarm-system")
        assert r.json()["previous_mode"] == "stay"

    def test_disarm_updates_state(self, client):
        client.post("/api/arm-system", json={})
        client.post("/api/disarm-system")
        assert system_state.armed is False


class TestAddUser:
    def test_add_user_success(self, client):
        r = client.post("/api/add-user", json={"name": "John", "pin": "4321"})
        assert r.status_code == 200
        assert r.json()["name"] == "John"

    def test_pin_not_in_response(self, client):
        r = client.post("/api/add-user", json={"name": "John", "pin": "4321"})
        body_str = str(r.json())
        assert "4321" not in body_str

    def test_masked_pin_in_response(self, client):
        r = client.post("/api/add-user", json={"name": "John", "pin": "4321"})
        assert "masked_pin" in r.json()
        assert r.json()["masked_pin"] == "4***"

    def test_duplicate_user_returns_409(self, client):
        client.post("/api/add-user", json={"name": "John", "pin": "4321"})
        r = client.post("/api/add-user", json={"name": "John", "pin": "9999"})
        assert r.status_code == 409

    def test_add_user_invalid_pin_non_numeric(self, client):
        r = client.post("/api/add-user", json={"name": "John", "pin": "abcd"})
        assert r.status_code == 422

    def test_add_user_empty_name(self, client):
        r = client.post("/api/add-user", json={"name": "", "pin": "1234"})
        assert r.status_code == 422

    def test_add_user_with_permissions(self, client):
        r = client.post("/api/add-user", json={"name": "John", "pin": "4321", "permissions": ["arm"]})
        assert r.status_code == 200
        assert r.json()["permissions"] == ["arm"]


class TestRemoveUser:
    def test_remove_by_name(self, client):
        client.post("/api/add-user", json={"name": "John", "pin": "4321"})
        r = client.post("/api/remove-user", json={"name": "John"})
        assert r.status_code == 200
        assert r.json()["removed"] == "John"

    def test_remove_nonexistent_returns_404(self, client):
        r = client.post("/api/remove-user", json={"name": "Nobody"})
        assert r.status_code == 404

    def test_remove_requires_name_or_pin(self, client):
        r = client.post("/api/remove-user", json={})
        assert r.status_code == 422

    def test_remove_by_pin(self, client):
        client.post("/api/add-user", json={"name": "John", "pin": "4321"})
        r = client.post("/api/remove-user", json={"pin": "4321"})
        assert r.status_code == 200
        assert r.json()["removed"] == "John"

    def test_remove_by_pin_not_found_returns_404(self, client):
        r = client.post("/api/remove-user", json={"pin": "9999"})
        assert r.status_code == 404


class TestSystemStatus:
    def test_get_status(self):
        status = system_state.get_status()
        assert "armed" in status
        assert "mode" in status
        assert "user_count" in status

    def test_status_reflects_arm(self):
        system_state.arm("home")
        status = system_state.get_status()
        assert status["armed"] is True
        assert status["mode"] == "home"


class TestGlobalExceptionHandler:
    def test_unhandled_exception_returns_500(self, monkeypatch):
        from fastapi.testclient import TestClient
        from app.state import SecuritySystemState

        def boom(self) -> list:
            raise RuntimeError("unexpected boom")

        monkeypatch.setattr(SecuritySystemState, "list_users", boom)
        # raise_server_exceptions=False so TestClient returns the 500 response
        # instead of re-raising the exception
        safe_client = TestClient(app, raise_server_exceptions=False)
        r = safe_client.get("/api/list-users")
        assert r.status_code == 500
        body = r.json()
        assert "error" in body
        assert "correlation_id" in body


class TestConsoleLogging:
    def test_console_log_format_starts_app(self, monkeypatch):
        """Smoke test: app can configure console logging without error."""
        monkeypatch.setenv("LOG_FORMAT", "console")
        from app import config
        original = config.settings.LOG_FORMAT
        config.settings.LOG_FORMAT = "console"
        try:
            from app.main import _configure_logging
            _configure_logging()  # should not raise
        finally:
            config.settings.LOG_FORMAT = original


class TestListUsers:
    def test_empty_list(self, client):
        r = client.get("/api/list-users")
        assert r.status_code == 200
        assert r.json()["users"] == []

    def test_lists_added_users(self, client):
        client.post("/api/add-user", json={"name": "John", "pin": "4321"})
        client.post("/api/add-user", json={"name": "Sarah", "pin": "5678"})
        r = client.get("/api/list-users")
        names = [u["name"] for u in r.json()["users"]]
        assert "John" in names
        assert "Sarah" in names

    def test_list_users_pins_masked(self, client):
        client.post("/api/add-user", json={"name": "John", "pin": "4321"})
        r = client.get("/api/list-users")
        body_str = str(r.json())
        assert "4321" not in body_str
