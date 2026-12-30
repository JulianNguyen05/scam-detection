from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCAM_")

    max_text_chars: int = 20_000
    max_turns: int = 300
    run_dir: Path = Path("models/web")


settings = Settings()
