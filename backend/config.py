from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = Field(default="ai-dev-os", alias="APP_NAME")
    app_env: str = Field(default="local", alias="APP_ENV")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    backend_cors_origins: str = Field(default="http://localhost:3000", alias="BACKEND_CORS_ORIGINS")
    database_url: str = Field(default="postgresql+asyncpg://ai_dev_os:ai_dev_os_password@localhost:5432/ai_dev_os", alias="DATABASE_URL")
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    ai_provider: str = Field(default="auto", alias="AI_PROVIDER")
    chroma_api_url: str = Field(default="", alias="CHROMA_API_URL")
    ollama_chat_model: str = Field(default="qwen2.5-coder:1.5b", alias="OLLAMA_CHAT_MODEL")
    ollama_embed_model: str = Field(default="nomic-embed-text:latest", alias="OLLAMA_EMBED_MODEL")
    chroma_persist_directory: str = Field(default="./vector_store/chroma", alias="CHROMA_PERSIST_DIRECTORY")
    repositories_root: str = Field(default="./repositories", alias="REPOSITORIES_ROOT")
    max_file_size_bytes: int = Field(default=1_000_000, alias="MAX_FILE_SIZE_BYTES")
    github_token: str = Field(default="", alias="GITHUB_TOKEN")
    github_account: str = Field(default="Lohithravi69", alias="GITHUB_ACCOUNT")
    tree_sitter_language_library: str = Field(default="", alias="TREE_SITTER_LANGUAGE_LIBRARY")
    jwt_secret_key: str = Field(default="", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=15, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    refresh_token_expire_days: int = Field(default=7, alias="REFRESH_TOKEN_EXPIRE_DAYS")
    token_encryption_key: str = Field(default="", alias="TOKEN_ENCRYPTION_KEY")
    token_encryption_keys: str = Field(default="", alias="TOKEN_ENCRYPTION_KEYS")
    secrets_dir: str = Field(default="./data/.keys", alias="SECRETS_DIR")
    owner_bootstrap_token: str = Field(default="", alias="OWNER_BOOTSTRAP_TOKEN")
    webauthn_require_uv: bool = Field(default=True, alias="WEBAUTHN_REQUIRE_UV")
    otel_exporter_endpoint: str = Field(default="", alias="OTEL_EXPORTER_OTLP_ENDPOINT")
    otel_service_name: str = Field(default="ai-dev-os", alias="OTEL_SERVICE_NAME")
    github_webhook_secret: str = Field(default="", alias="GITHUB_WEBHOOK_SECRET")
    rate_limit_max_requests: int = Field(default=120, alias="RATE_LIMIT_MAX_REQUESTS")
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS")
    rate_limit_redis_enabled: bool = Field(default=True, alias="RATE_LIMIT_REDIS_ENABLED")
    preview_base_port: int = Field(default=9100, alias="PREVIEW_BASE_PORT")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
