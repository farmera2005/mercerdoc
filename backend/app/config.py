from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Core
    database_url: str = "postgresql://filing_cabinet:filing_cabinet@localhost:5432/filing_cabinet"
    jwt_secret: str = "change-me-dev-only"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 8

    # Envelope encryption. master_key must be a 32-byte key, base64-encoded.
    # Generate with: python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
    master_key_b64: str = ""

    # Storage
    storage_root: str = "./storage"

    # AI scanning (Claude API)
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5"
    ai_scan_enabled: bool = True

    # Embeddings (Voyage AI, Anthropic's recommended embeddings partner)
    voyage_api_key: str = ""
    voyage_model: str = "voyage-3"
    embedding_dim: int = 1024
    semantic_search_enabled: bool = True

    # CORS
    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
