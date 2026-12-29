import logging
from pathlib import Path

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    groq_api_key: str = Field(min_length=1)
    groq_model: str = Field(min_length=1)
    policies_dir: Path = PROJECT_ROOT / "policies"
    data_dir: Path = PROJECT_ROOT / "data"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_size: int = 400
    chunk_overlap: int = 40
    bm25_top_k: int = 10
    dense_top_k: int = 10
    retrieve_top_k: int = 5
    rrf_k: int = 60
    bm25_min_score: float = 3.0
    dense_min_score: float = 0.38
    max_question_length: int = 500
    max_history_turns: int = 8
    groq_timeout_s: float = 30.0


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        missing = ", ".join(
            str(error["loc"][0]).upper() for error in exc.errors() if error["loc"]
        )
        logger.error("Missing or invalid settings: %s", missing)
        raise RuntimeError(
            f"Missing or invalid settings: {missing}. Copy .env.example to .env."
        ) from exc
