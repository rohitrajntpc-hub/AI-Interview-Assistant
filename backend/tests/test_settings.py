import pytest
from pydantic import ValidationError

from app.core import Settings


def test_deployment_settings_accept_pasted_whitespace(monkeypatch):
    monkeypatch.setenv("APP_ENV", "\tproduction ")
    monkeypatch.setenv("AI_MODE", "\tmock")
    monkeypatch.setenv("COOKIE_PATH", "\t/api/auth ")
    monkeypatch.setenv("COOKIE_SAMESITE", " lax ")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("DATABASE_URL", "  postgresql://localhost/interview  ")

    settings = Settings(_env_file=None)
    assert settings.app_env == "production"
    assert settings.ai_mode == "mock"
    assert settings.cookie_path == "/api/auth"
    assert settings.cookie_samesite == "lax"
    assert settings.database_url == "postgresql+psycopg://localhost/interview"


def test_startup_validation_does_not_print_invalid_setting_input(monkeypatch):
    impossible_mode = "sensitive-value-accidentally-pasted"
    monkeypatch.setenv("AI_MODE", impossible_mode)
    with pytest.raises(ValidationError) as failure:
        Settings(_env_file=None)
    assert "ai_mode" in str(failure.value)
    assert impossible_mode not in str(failure.value)


def test_gemini_mode_requires_nonblank_key(monkeypatch):
    monkeypatch.setenv("AI_MODE", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "   ")
    with pytest.raises(ValidationError, match="GEMINI_API_KEY is required"):
        Settings(_env_file=None)
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    assert Settings(_env_file=None).ai_mode == "gemini"
