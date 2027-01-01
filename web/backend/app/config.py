from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCAM_")

    max_text_chars: int = 20_000
    max_turns: int = 300
    max_audio_mb: int = 24  # nginx chặn ở 25 MB
    max_audio_minutes: float = 10
    asr_vi: str = "large-v3-turbo"  # tên của faster-whisper hoặc thư mục CTranslate2
    asr_en: str = "large-v3-turbo"
    run_dir: Path = Path("models/web")


settings = Settings()
