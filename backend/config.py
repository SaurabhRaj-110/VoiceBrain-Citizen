from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]
NOTICE = "VoiceBrain helps you understand and prepare for a service journey. It does not make official eligibility decisions or submit applications on your behalf."


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        extra="ignore",
        validate_assignment=True,
        hide_input_in_errors=True,
    )
    approved_pack_sha256: str = ""
    live_ai: bool = False
    gemini_api_key: SecretStr = Field(
        default_factory=lambda: SecretStr(""), exclude=True, repr=False
    )
    gemini_model: str = "gemini-2.5-flash"
    stt_provider: Literal["browser", "gemini", "scribe"] = "browser"
    tts_provider: Literal["browser", "elevenlabs"] = "browser"
    elevenlabs_api_key: SecretStr = Field(
        default_factory=lambda: SecretStr(""), exclude=True, repr=False
    )
    elevenlabs_model: str = "eleven_flash_v2_5"
    elevenlabs_voice_id: str = "JBFqnCBsd6RMkjVDRZzb"
    database: Path = ROOT / "var/cases.sqlite3"
    origins: str = "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173,http://127.0.0.1:5173"

    service: Literal["prayagraj", "fixture"] = "prayagraj"
    hosted: bool = False
    provider_calls_per_minute: int = Field(60, ge=0, le=600)
    secure_cookie: bool = False
    require_account: bool = False
    session_hours: int = Field(12, ge=1, le=168)
    retention_days: int = Field(7, ge=1, le=90)
    requests_per_minute: int = Field(120, ge=1, le=2000)
    elevenlabs_hindi_voice_id: str = ""
    ocr_languages: str = Field("eng", pattern=r"^[a-z]{3}(\+[a-z]{3})*$")

    @property
    def ai(self):
        return self.live_ai and bool(self.gemini_api_key)

    @property
    def stt(self):
        if self.stt_provider == "scribe":
            return "scribe" if self.live_ai and self.elevenlabs_api_key else "browser"
        return self.stt_provider if self.ai else "browser"

    @property
    def tts(self):
        return (
            self.tts_provider if self.live_ai and self.elevenlabs_api_key else "browser"
        )
