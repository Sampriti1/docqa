from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_NAME: str = "DocQA API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production-use-long-random-string"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # MongoDB
    MONGODB_URL: str = "mongodb://localhost:27017"
    MONGODB_DB: str = "docqa"

    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "llama-3.1-8b-instant"
    OPENAI_EMBEDDING_MODEL: str = "nomic-embed-text"
    GROQ_API_KEY: str = ""
    # Whisper (uses OpenAI API)
    WHISPER_MODEL: str = "whisper-1"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    CACHE_TTL: int = 3600  # 1 hour

    # File storage
    UPLOAD_DIR: str = "/tmp/docqa_uploads"
    MAX_FILE_SIZE_MB: int = 100
    ALLOWED_EXTENSIONS: list = ["pdf", "mp3", "mp4", "wav", "m4a", "webm", "ogg"]

    # FAISS
    FAISS_INDEX_PATH: str = "/tmp/docqa_faiss"
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    TOP_K_RESULTS: int = 5

    # CORS
    CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:5173"]

    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60  # seconds

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
