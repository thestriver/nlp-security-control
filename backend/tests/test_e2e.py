"""
E2E tests — complete user journey scenarios through the full HTTP stack.

Each test simulates a realistic end-to-end user flow from HTTP request to
final system state, exercising the entire pipeline:
  Browser/client → POST /nl/execute → NLP parser → dispatch → in-memory state

These tests treat the system as a black box: input is natural language text,
output is system state and structured responses.
"""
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


def nl(client, text: str) -> dict:
    """Helper: POST /nl/execute and return response body."""
    r = client.post("/nl/execute", json={"text": text})
    assert r.status_code == 200
    return r.json()


class TestScenarioWeekendGuest:
    """
    Scenario: User sets up a weekend guest (the mother-in-law example).
    Full flow: add guest → verify in user list → guest accesses system →
               weekend ends, remove guest → verify removed.
    """

    def test_full_weekend_guest_journey(self, client):
        # Step 1: Add weekend guest via natural language
        r = nl(client,
            "My mother-in-law is coming to stay for the weekend, "
            "make sure she can arm and disarm our system using passcode 1234"
        )
        assert r["intent"] == "ADD_USER"
        assert r["api_response"]["name"] == "Mother-In-Law"
        assert "1234" not in str(r["api_response"])  # PIN masked in response

        # Step 2: Verify guest appears in user list
        r = nl(client, "show me all users")
        assert r["intent"] == "LIST_USERS"
        user_names = [u["name"] for u in r["api_response"]["users"]]
        assert "Mother-In-Law" in user_names

        # Step 3: Guest arms the system
        r = nl(client, "arm the system")
        assert r["intent"] == "ARM_SYSTEM"
        assert r["api_response"]["armed"] is True

        # Step 4: Guest disarms
        r = nl(client, "turn off the alarm now")
        assert r["intent"] == "DISARM_SYSTEM"
        assert r["api_response"]["armed"] is False

        # Step 5: Weekend over — remove guest
        r = nl(client, "remove user Mother-In-Law")
        assert r["intent"] == "REMOVE_USER"
        assert r["api_response"]["removed"] == "Mother-In-Law"

        # Step 6: Confirm guest is gone
        r = nl(client, "list users")
        user_names = [u["name"] for u in r["api_response"]["users"]]
        assert "Mother-In-Law" not in user_names


class TestScenarioMultipleUsers:
    """
    Scenario: Admin adds two users, lists them, removes one, confirms state.
    """

    def test_multi_user_management(self, client):
        # Add two users
        nl(client, "add user John with pin 4321")
        nl(client, "add user Sarah with pin 5678")

        # List both
        r = nl(client, "show me all users")
        names = [u["name"] for u in r["api_response"]["users"]]
        assert "John" in names
        assert "Sarah" in names
        assert len(names) == 2

        # Remove one
        nl(client, "remove user John")

        # Only Sarah remains
        r = nl(client, "list all users")
        names = [u["name"] for u in r["api_response"]["users"]]
        assert "John" not in names
        assert "Sarah" in names
        assert len(names) == 1


class TestScenarioArmDisarmCycle:
    """
    Scenario: Full arm → verify → disarm → verify cycle with different modes.
    """

    def test_arm_disarm_away_mode(self, client):
        r = nl(client, "arm the system")
        assert r["api_response"]["armed"] is True
        assert r["api_response"]["mode"] == "away"
        assert system_state.armed is True

        r = nl(client, "disarm the system")
        assert r["api_response"]["armed"] is False
        assert r["api_response"]["previous_mode"] == "away"
        assert system_state.armed is False

    def test_arm_stay_mode_then_disarm(self, client):
        r = nl(client, "please activate the alarm to stay mode")
        assert r["api_response"]["mode"] == "stay"

        r = nl(client, "turn off the alarm now")
        assert r["api_response"]["previous_mode"] == "stay"

    def test_sesame_commands(self, client):
        # Bonus: creative commands
        r = nl(client, "sesame close")
        assert r["intent"] == "ARM_SYSTEM"
        assert r["api_response"]["armed"] is True

        r = nl(client, "sesame open")
        assert r["intent"] == "DISARM_SYSTEM"
        assert r["api_response"]["armed"] is False


class TestScenarioTemporaryUser:
    """
    Scenario: Add a temporary user with a time-bounded access window.
    """

    def test_temporary_user_with_time_range(self, client):
        r = nl(client, "add a temporary user Sarah, pin 5678 from today 5pm to Sunday 10am")
        assert r["intent"] == "ADD_USER"
        assert r["api_response"]["name"] == "Sarah"
        assert r["api_response"].get("start_time") is not None
        assert r["api_response"].get("end_time") is not None
        # Confirm permissions default
        assert "arm" in r["api_response"]["permissions"]

    def test_temporary_user_appears_in_list(self, client):
        nl(client, "add a temporary user Sarah, pin 5678 from today 5pm to Sunday 10am")
        r = nl(client, "who has access")
        names = [u["name"] for u in r["api_response"]["users"]]
        assert "Sarah" in names


class TestScenarioSecurityProperties:
    """
    Scenario: Verify security invariants hold across all operations.
    """

    def test_pin_never_exposed_in_any_nl_response(self, client):
        r = nl(client, "add user John with pin 4321")
        assert "4321" not in str(r["api_response"])
        assert r.get("entities", {}).get("pin") == "4***"

        r = nl(client, "show me all users")
        assert "4321" not in str(r["api_response"])

    def test_correlation_id_consistent_through_flow(self, client):
        cid = "e2e-trace-abc123"
        r = client.post(
            "/nl/execute",
            json={"text": "arm the system"},
            headers={"X-Correlation-ID": cid},
        )
        assert r.json()["correlation_id"] == cid
        assert r.headers["x-correlation-id"] == cid

    def test_healthz_always_available(self, client):
        # Health endpoint should respond even with heavy state
        for i in range(5):
            nl(client, f"add user User{i} with pin 100{i}")
        r = client.get("/healthz")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
        assert r.json()["uptime_seconds"] >= 0

    def test_unknown_commands_do_not_crash_system(self, client):
        for text in ["order a pizza", "hello world", "what time is it", "???"]:
            r = nl(client, text)
            assert r["intent"] == "UNKNOWN"
        # System still works after unknown commands
        r = nl(client, "arm the system")
        assert r["api_response"]["armed"] is True
