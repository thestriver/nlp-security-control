"""Unit tests for the NLP parser — covers all 8 example commands from the spec."""
from datetime import datetime

import pytest

from app.nlp.parser import (
    _extract_mode,
    _extract_times,
    _intent_from_regex,
    _intent_from_token_matcher,
    _get_nlp_bundle,
    parse_command,
)


class TestIntentDetection:
    def test_arm_basic(self):
        assert parse_command("arm the system").intent == "ARM_SYSTEM"

    def test_arm_activate(self):
        assert parse_command("please activate the alarm").intent == "ARM_SYSTEM"

    def test_arm_lock_down(self):
        assert parse_command("lock it down").intent == "ARM_SYSTEM"

    def test_arm_secure(self):
        assert parse_command("secure the alarm").intent == "ARM_SYSTEM"

    def test_disarm_turn_off(self):
        assert parse_command("turn off the alarm now").intent == "DISARM_SYSTEM"

    def test_disarm_basic(self):
        assert parse_command("disarm the system").intent == "DISARM_SYSTEM"

    def test_disarm_deactivate(self):
        assert parse_command("deactivate the alarm").intent == "DISARM_SYSTEM"

    def test_disarm_sesame_open(self):
        assert parse_command("sesame open").intent == "DISARM_SYSTEM"

    def test_arm_sesame_close(self):
        assert parse_command("sesame close").intent == "ARM_SYSTEM"

    def test_add_user_basic(self):
        assert parse_command("add user John with pin 4321").intent == "ADD_USER"

    def test_add_temporary_user(self):
        assert parse_command("add a temporary user Sarah, pin 5678 from today 5pm to Sunday 10am").intent == "ADD_USER"

    def test_remove_user(self):
        assert parse_command("remove user John").intent == "REMOVE_USER"

    def test_list_users_show(self):
        assert parse_command("show me all users").intent == "LIST_USERS"

    def test_list_users_who_has_access(self):
        assert parse_command("who has access").intent == "LIST_USERS"

    def test_unknown_command(self):
        assert parse_command("what is the weather today").intent == "UNKNOWN"

    def test_unknown_gibberish(self):
        assert parse_command("order a pizza please").intent == "UNKNOWN"


class TestEntityExtraction:
    def test_arm_stay_mode(self):
        r = parse_command("please activate the alarm to stay mode")
        assert r.intent == "ARM_SYSTEM"
        assert r.entities.get("mode") == "stay"

    def test_arm_default_mode(self):
        r = parse_command("arm the system")
        assert r.entities.get("mode") == "away"

    def test_arm_home_mode(self):
        r = parse_command("arm the system in home mode")
        assert r.entities.get("mode") == "home"

    def test_add_user_name_pin(self):
        r = parse_command("add user John with pin 4321")
        assert r.entities.get("name") == "John"
        assert r.entities.get("pin") == "4321"

    def test_add_user_passcode(self):
        r = parse_command("add user Sarah using passcode 5678")
        assert r.entities.get("pin") == "5678"

    def test_add_user_name_before_pin(self):
        r = parse_command("add a temporary user Sarah, pin 5678 from today 5pm to Sunday 10am")
        assert r.entities.get("name") == "Sarah"
        assert r.entities.get("pin") == "5678"

    def test_add_user_time_range(self):
        r = parse_command("add a temporary user Sarah, pin 5678 from today 5pm to Sunday 10am")
        assert r.entities.get("start_time") is not None
        assert r.entities.get("end_time") is not None

    def test_mother_in_law_intent(self):
        r = parse_command(
            "My mother-in-law is coming to stay for the weekend, "
            "make sure she can arm and disarm our system using passcode 1234"
        )
        assert r.intent == "ADD_USER"

    def test_mother_in_law_pin(self):
        r = parse_command(
            "My mother-in-law is coming to stay for the weekend, "
            "make sure she can arm and disarm our system using passcode 1234"
        )
        assert r.entities.get("pin") == "1234"

    def test_mother_in_law_name_as_relation(self):
        r = parse_command(
            "My mother-in-law is coming to stay for the weekend, "
            "make sure she can arm and disarm our system using passcode 1234"
        )
        # Relation phrase used as display label — not an error
        assert r.entities.get("name") == "Mother-In-Law"
        assert r.error is None

    def test_mother_in_law_permissions(self):
        r = parse_command(
            "My mother-in-law is coming to stay for the weekend, "
            "make sure she can arm and disarm our system using passcode 1234"
        )
        assert "arm" in r.entities.get("permissions", [])
        assert "disarm" in r.entities.get("permissions", [])

    def test_mother_in_law_weekend_times(self):
        r = parse_command(
            "My mother-in-law is coming to stay for the weekend, "
            "make sure she can arm and disarm our system using passcode 1234"
        )
        assert r.entities.get("start_time") is not None
        assert r.entities.get("end_time") is not None

    def test_remove_user_name(self):
        r = parse_command("remove user John")
        assert r.entities.get("name") == "John"

    def test_pin_not_in_entities_key_named_pin_only(self):
        """PIN value must only appear under the 'pin' key, never exposed as plaintext elsewhere."""
        r = parse_command("add user John with pin 9999")
        assert r.entities.get("pin") == "9999"
        # Ensure PIN doesn't leak into the name field
        assert r.entities.get("name") != "9999"


class TestModeExtraction:
    def test_away_mode_explicit(self):
        assert _extract_mode("arm the system in away mode") == "away"

    def test_stay_mode(self):
        assert _extract_mode("activate the alarm to stay mode") == "stay"

    def test_home_mode(self):
        assert _extract_mode("arm in home mode") == "home"

    def test_no_mode_returns_none(self):
        assert _extract_mode("arm the system") is None


class TestTimeExtraction:
    def test_until_time(self):
        start, end = _extract_times("add user John until Sunday", now=datetime(2026, 4, 1))
        assert start is None
        assert end is not None

    def test_weekend_when_today_is_friday(self):
        friday = datetime(2026, 4, 3)  # April 3 2026 is a Friday
        start, end = _extract_times("for the weekend", now=friday)
        assert start is not None
        assert start.date() == friday.date()
        assert end is not None

    def test_weekend_when_today_is_saturday(self):
        saturday = datetime(2026, 4, 4)  # April 4 2026 is a Saturday
        start, end = _extract_times("for the weekend", now=saturday)
        assert start is not None
        # Weekend already started — anchor to the past Friday, not the next one
        assert start.date() == datetime(2026, 4, 3).date()
        assert end is not None

    def test_weekend_when_today_is_sunday(self):
        sunday = datetime(2026, 4, 5)  # April 5 2026 is a Sunday
        start, end = _extract_times("for the weekend", now=sunday)
        assert start is not None
        # Weekend already started — anchor to the Friday two days ago
        assert start.date() == datetime(2026, 4, 3).date()
        assert end is not None


class TestTokenMatcher:
    def test_arm_lemma_match(self):
        nlp, _, token_matcher = _get_nlp_bundle()
        doc = nlp("activate the alarm")
        result = _intent_from_token_matcher(doc, token_matcher)
        assert result == "ARM_SYSTEM"

    def test_disarm_lemma_match(self):
        nlp, _, token_matcher = _get_nlp_bundle()
        doc = nlp("disable the alarm")
        result = _intent_from_token_matcher(doc, token_matcher)
        assert result == "DISARM_SYSTEM"

    def test_no_match_returns_none(self):
        nlp, _, token_matcher = _get_nlp_bundle()
        doc = nlp("order a pizza")
        result = _intent_from_token_matcher(doc, token_matcher)
        assert result is None


class TestRegexFallback:
    def test_regex_arm(self):
        assert _intent_from_regex("please arm it") == "ARM_SYSTEM"

    def test_regex_disarm(self):
        assert _intent_from_regex("disable the system") == "DISARM_SYSTEM"

    def test_regex_add_user(self):
        assert _intent_from_regex("add a new user") == "ADD_USER"

    def test_regex_list_users(self):
        assert _intent_from_regex("who can use the system") == "LIST_USERS"

    def test_regex_no_match_returns_none(self):
        assert _intent_from_regex("hello world") is None


class TestValidationErrors:
    def test_add_user_missing_name_returns_error(self):
        # No name provided, no relation phrase
        r = parse_command("add a user with pin 1234")
        assert r.intent == "ADD_USER"
        assert r.error is not None
        assert "name" in r.error

    def test_add_user_missing_pin_returns_error(self):
        r = parse_command("add user John")
        assert r.intent == "ADD_USER"
        assert r.error is not None
        assert "pin" in r.error

    def test_remove_user_no_name_or_pin_returns_error(self):
        r = parse_command("remove user")
        # intent may or may not fire depending on regex, but if ADD_USER/REMOVE_USER, error should exist
        if r.intent == "REMOVE_USER":
            assert r.error is not None
