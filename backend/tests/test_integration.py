"""Integration tests: full NL → parse → dispatch → state → response flows."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.state import system_state


@pytest.fixture(autouse=True)
def reset_state():
    system_state.armed = False
    system_state.arm_mode = None
    system_state.users.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)


class TestNLArm:
    def test_arm_system(self, client):
        r = client.post("/nl/execute", json={"text": "arm the system"})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "ARM_SYSTEM"
        assert body["api_call"] is not None
        assert "/api/arm-system" in body["api_call"]
        assert body["api_response"]["armed"] is True

    def test_arm_stay_mode(self, client):
        r = client.post("/nl/execute", json={"text": "please activate the alarm to stay mode"})
        body = r.json()
        assert body["intent"] == "ARM_SYSTEM"
        assert body["api_response"]["mode"] == "stay"

    def test_disarm_system(self, client):
        client.post("/nl/execute", json={"text": "arm the system"})
        r = client.post("/nl/execute", json={"text": "turn off the alarm now"})
        body = r.json()
        assert body["intent"] == "DISARM_SYSTEM"
        assert body["api_response"]["armed"] is False


class TestNLAddUser:
    def test_add_user_basic(self, client):
        r = client.post("/nl/execute", json={"text": "add user John with pin 4321"})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "ADD_USER"
        assert body["api_response"].get("name") == "John"

    def test_pin_never_in_api_response(self, client):
        r = client.post("/nl/execute", json={"text": "add user John with pin 4321"})
        body = r.json()
        # PIN must not appear in the security API response (only masked_pin allowed)
        api_response_str = str(body["api_response"])
        assert "4321" not in api_response_str
        assert body["entities"].get("pin") == "4***"

    def test_mother_in_law_command(self, client):
        r = client.post("/nl/execute", json={
            "text": (
                "My mother-in-law is coming to stay for the weekend, "
                "make sure she can arm and disarm our system using passcode 1234"
            )
        })
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "ADD_USER"
        assert body["api_response"].get("name") == "Mother-In-Law"
        # PIN must not appear in the API response (only masked_pin allowed)
        assert "1234" not in str(body["api_response"])
        assert body["entities"].get("pin") == "1***"

    def test_add_user_missing_pin_returns_error(self, client):
        r = client.post("/nl/execute", json={"text": "add user John"})
        body = r.json()
        assert body["intent"] == "ADD_USER"
        assert "error" in body["api_response"]

    def test_duplicate_user_returns_error(self, client):
        client.post("/nl/execute", json={"text": "add user John with pin 4321"})
        r = client.post("/nl/execute", json={"text": "add user John with pin 4321"})
        body = r.json()
        assert "error" in body["api_response"]


class TestNLListRemove:
    def test_list_users_empty(self, client):
        r = client.post("/nl/execute", json={"text": "show me all users"})
        body = r.json()
        assert body["intent"] == "LIST_USERS"
        assert body["api_response"]["users"] == []

    def test_full_workflow(self, client):
        # add → list → remove → list
        client.post("/nl/execute", json={"text": "add user Sarah with pin 5678"})

        r = client.post("/nl/execute", json={"text": "show me all users"})
        names = [u["name"] for u in r.json()["api_response"]["users"]]
        assert "Sarah" in names

        client.post("/nl/execute", json={"text": "remove user Sarah"})

        r = client.post("/nl/execute", json={"text": "list users"})
        names = [u["name"] for u in r.json()["api_response"]["users"]]
        assert "Sarah" not in names


class TestNLCorrelationID:
    def test_correlation_id_propagated(self, client):
        r = client.post(
            "/nl/execute",
            json={"text": "arm the system"},
            headers={"X-Correlation-ID": "test-trace-123"},
        )
        body = r.json()
        assert body["correlation_id"] == "test-trace-123"
        assert r.headers["x-correlation-id"] == "test-trace-123"

    def test_correlation_id_auto_generated(self, client):
        r = client.post("/nl/execute", json={"text": "arm the system"})
        body = r.json()
        assert body["correlation_id"]
        assert len(body["correlation_id"]) > 0


class TestNLRemoveEdgeCases:
    def test_nl_remove_user_not_found(self, client):
        # "Alice" is recognized as PERSON by spaCy → name extracted → tries remove → UserNotFoundError
        r = client.post("/nl/execute", json={"text": "remove user Alice"})
        body = r.json()
        assert body["intent"] == "REMOVE_USER"
        assert "error" in body["api_response"]

    def test_nl_remove_user_missing_target(self, client):
        # NL parser fires REMOVE_USER but extracts no name or pin
        r = client.post("/nl/execute", json={"text": "remove user"})
        body = r.json()
        # If REMOVE_USER intent with no name/pin, error is returned
        if body["intent"] == "REMOVE_USER":
            assert "error" in body["api_response"]


class TestNLAddUserEdgeCases:
    def test_nl_add_user_generic_exception_fallback(self, client, monkeypatch):
        """Generic exceptions in add-user dispatch are caught and returned gracefully."""
        from app.state import SecuritySystemState

        def boom(self, req):
            raise Exception("database exploded")

        monkeypatch.setattr(SecuritySystemState, "add_user", boom)
        r = client.post("/nl/execute", json={"text": "add user John with pin 1234"})
        body = r.json()
        assert body["intent"] == "ADD_USER"
        assert "error" in body["api_response"]


class TestNLUnknown:
    def test_unknown_intent(self, client):
        r = client.post("/nl/execute", json={"text": "order a pizza"})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "UNKNOWN"
        assert "error" in body["api_response"]

    def test_empty_text_rejected(self, client):
        r = client.post("/nl/execute", json={"text": ""})
        assert r.status_code == 422
