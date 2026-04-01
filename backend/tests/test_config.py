import pytest
from pydantic import ValidationError

from app.config import Settings


def test_log_level_invalid_rejected():
    with pytest.raises(ValidationError, match="LOG_LEVEL"):
        Settings(LOG_LEVEL="nope")


def test_log_format_invalid_rejected():
    with pytest.raises(ValidationError, match="LOG_FORMAT"):
        Settings(LOG_FORMAT="syslog")


def test_default_arm_mode_invalid_rejected():
    with pytest.raises(ValidationError, match="DEFAULT_ARM_MODE"):
        Settings(DEFAULT_ARM_MODE="vacation")


def test_log_level_normalized_uppercase():
    s = Settings(LOG_LEVEL="debug")
    assert s.LOG_LEVEL == "DEBUG"


def test_log_format_normalized_lowercase():
    s = Settings(LOG_FORMAT="CONSOLE")
    assert s.LOG_FORMAT == "console"
