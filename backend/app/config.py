from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SpareLink AI"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DATABASE_URL: str = "sqlite:///./sparelink.db"
    JWT_SECRET: str = "sparelink-local-dev-secret-key-change-in-production-32b"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = ""

    AI_PROVIDER: str = "deterministic"
    OCR_PROVIDER: str = "auto"
    EMBEDDING_PROVIDER: str = "local_tfidf"
    GEMINI_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"

    UPLOAD_DIRECTORY: str = "./uploads"
    DEMO_MODE: bool = True
    DEMO_RESET_SECRET: str = ""
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB

    @property
    def normalized_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg" not in url and "+psycopg2" not in url:
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def cors_origins(self) -> List[str]:
        origins = [
            self.FRONTEND_URL.strip().rstrip("/"),
            "http://127.0.0.1:3000",
            "http://localhost:3000",
        ]
        if self.CORS_ORIGINS:
            for item in self.CORS_ORIGINS.split(","):
                cleaned = item.strip().rstrip("/")
                if cleaned:
                    origins.append(cleaned)
        return list(dict.fromkeys(o for o in origins if o))

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIRECTORY).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
