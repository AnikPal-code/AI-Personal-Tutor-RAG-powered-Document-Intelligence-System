from pathlib import Path
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    UPLOAD_DIR: str = "uploads"
    CHROMA_DB_PATH: str = "chroma_db"
    LIBRARY_DB_PATH: str = "library.sqlite3"
    OPENAI_API_KEY: SecretStr | None = None
    OPENAI_MODEL: str = "gpt-6-luna"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

settings = Settings()
