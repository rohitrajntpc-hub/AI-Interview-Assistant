from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Source = Literal["mock", "openai", "gemini"]

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", hide_input_in_errors=True)
    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://postgres@127.0.0.1:55432/interview"
    jwt_secret: SecretStr = SecretStr("")
    cors_origins: str = "http://localhost:5173"
    cookie_secure: bool = False
    cookie_path: str = Field(default="/auth", pattern=r"^/[A-Za-z0-9/_-]*$")
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    data_dir: Path = ROOT / "data"
    upload_dir: Path | None = None
    report_dir: Path | None = None
    log_dir: Path | None = None
    ai_mode: Source = "mock"
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = Field(default="gemini-3.1-flash-lite", pattern=r"^gemini-[a-z0-9.-]+$")
    max_questions: int = Field(default=12, ge=2, le=24)
    max_ai_tokens: int = Field(default=90000, ge=3000, le=150000)

    @field_validator("app_env", "ai_mode", "cookie_path", "cookie_samesite", "database_url", mode="before")
    @classmethod
    def strip_deployment_whitespace(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("database_url")
    @classmethod
    def postgres_dialect(cls, value: str) -> str:
        if value.startswith(("postgres://", "postgresql://")):
            return "postgresql+psycopg://" + value.split("://", 1)[1]
        return value

    @model_validator(mode="after")
    def validate_configuration(self):
        secret = self.jwt_secret.get_secret_value()
        if len(secret.encode()) < 32 or secret.startswith("replace-with-"):
            raise ValueError("JWT_SECRET must be at least 32 bytes of private random text")
        if (self.app_env == "production" or self.cookie_samesite == "none") and not self.cookie_secure:
            raise ValueError("Set COOKIE_SECURE=true for production or SameSite=None")
        if self.ai_mode == "openai" and not (self.openai_api_key and self.openai_api_key.get_secret_value().strip()):
            raise ValueError("OPENAI_API_KEY is required in OpenAI mode")
        if self.ai_mode == "gemini" and not (self.gemini_api_key and self.gemini_api_key.get_secret_value().strip()):
            raise ValueError("GEMINI_API_KEY is required in Gemini mode")
        self.upload_dir = self.upload_dir or self.data_dir / "uploads"
        self.report_dir = self.report_dir or self.data_dir / "reports"
        self.log_dir = self.log_dir or self.data_dir / "logs"
        return self

    @property
    def uploads(self) -> Path:
        return self.upload_dir or self.data_dir / "uploads"

    @property
    def reports(self) -> Path:
        return self.report_dir or self.data_dir / "reports"

    @property
    def logs(self) -> Path:
        return self.log_dir or self.data_dir / "logs"

    @property
    def origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
