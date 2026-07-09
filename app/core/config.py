"""
Konfigurasi aplikasi menggunakan pydantic-settings.
Semua nilai dibaca dari environment variables / file .env
"""

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── App ──────────────────────────────────────────────────────────────────
    APP_NAME: str = "Economic Intelligence Platform"
    APP_ENV: str = Field("development", env="APP_ENV")
    DEBUG: bool = Field(False, env="DEBUG")
    SECRET_KEY: str = Field("change-me-in-production", env="SECRET_KEY")

    # ── Database (MySQL) ──────────────────────────────────────────────────────
    DB_HOST: str = Field("localhost", env="DB_HOST")
    DB_PORT: int = Field(3306, env="DB_PORT")
    DB_USER: str = Field("root", env="DB_USER")
    DB_PASSWORD: str = Field("", env="DB_PASSWORD")
    DB_NAME: str = Field("economic_intelligence", env="DB_NAME")
    DB_POOL_SIZE: int = Field(10, env="DB_POOL_SIZE")
    DB_MAX_OVERFLOW: int = Field(20, env="DB_MAX_OVERFLOW")

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"mysql+aiomysql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            f"?charset=utf8mb4"
        )

    # ── Gemini / LLM ─────────────────────────────────────────────────────────
    GEMINI_API_KEY: str = Field("", env="GEMINI_API_KEY")

    # ── OpenRouter / LLM ─────────────────────────────────────────────────────
    OPENROUTER_API_KEY: str = Field("", env="OPENROUTER_API_KEY")
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    
    # ── LLM Fallback Chain ───────────────────────────────────────────────────
    LLM_CHAIN_MODELS: list = [
        {"provider": "gemini", "model": "gemini-3.5-flash"},
        {"provider": "openrouter", "model": "nvidia/nemotron-super-49b-v1:free"},
        {"provider": "openrouter", "model": "openai/gpt-oss-120b:free"}
    ]
    LLM_REQUEST_TIMEOUT: int = 15

    # ── HuggingFace / NLP ─────────────────────────────────────────────────────
    HF_MODEL_SENTIMENT: str = Field(
        "mdhugol/indonesia-bert-sentiment-classifier",
        env="HF_MODEL_SENTIMENT",
    )
    HF_ENABLE_SENTIMENT_MODEL: bool = Field(False, env="HF_ENABLE_SENTIMENT_MODEL")
    HF_MODEL_EMBEDDING: str = "intfloat/multilingual-e5-small"
    HF_MODEL_ZERO_SHOT: str = "facebook/bart-large-mnli"
    HF_ENABLE_ZERO_SHOT: bool = Field(True, env="HF_ENABLE_ZERO_SHOT")
    HF_CACHE_DIR: str = "./models"

    # ── FAISS Vector DB ───────────────────────────────────────────────────────
    FAISS_INDEX_PATH: str = "./vector_db/faiss_index"
    FAISS_EMBEDDING_DIM: int = 384
    RAG_TOP_K: int = 5
    RAG_SIMILARITY_THRESHOLD: float = 0.7

    # ── Scraping ──────────────────────────────────────────────────────────────
    SCRAPE_DAYS_BACK: int = Field(30, env="SCRAPE_DAYS_BACK")
    SCRAPE_REQUEST_TIMEOUT: int = 30
    SCRAPE_MAX_RETRIES: int = 3
    SCRAPE_DELAY_SECONDS: float = 1.0
    # Jumlah artikel terbaik yang dipilih per pipeline run (setelah deduplikasi)
    PIPELINE_MAX_ARTICLES: int = Field(10, env="PIPELINE_MAX_ARTICLES")

    # ── CORS ──────────────────────────────────────────────────────────────────
    CORS_ORIGINS: List[str] = ["http://localhost:8501", "http://localhost:3000", "http://localhost:5173"]

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = Field("INFO", env="LOG_LEVEL")
    LOG_FILE: str = "logs/app.log"

    # ── Knowledge Base ────────────────────────────────────────────────────────
    KNOWLEDGE_BASE_DIR: str = "./app/knowledge_base"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()