"""Application configuration using pydantic-settings."""
from pydantic_settings import BaseSettings
from pydantic import Field


class DatabaseSettings(BaseSettings):
    host: str = "localhost"
    port: int = 5432
    name: str = "ai_platform"
    user: str = "ai_platform"
    password: str = "ai_platform_dev"
    min_connections: int = 5
    max_connections: int = 20
    ssl: bool = False

    model_config = {"env_prefix": "DB_"}

    @property
    def dsn(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"


class RedisSettings(BaseSettings):
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: str | None = None

    model_config = {"env_prefix": "REDIS_"}

    @property
    def url(self) -> str:
        auth = f":{self.password}@" if self.password else ""
        return f"redis://{auth}{self.host}:{self.port}/{self.db}"


class RabbitMQSettings(BaseSettings):
    host: str = "localhost"
    port: int = 5672
    user: str = "guest"
    password: str = "guest"
    vhost: str = "/"

    model_config = {"env_prefix": "RABBITMQ_"}

    @property
    def url(self) -> str:
        return f"amqp://{self.user}:{self.password}@{self.host}:{self.port}/{self.vhost}"


class QdrantSettings(BaseSettings):
    host: str = "localhost"
    port: int = 6333
    grpc_port: int = 6334
    api_key: str | None = None
    prefer_grpc: bool = True

    model_config = {"env_prefix": "QDRANT_"}


class StorageSettings(BaseSettings):
    type: str = "local"
    local_base_path: str = "/data/storage"
    max_file_size_mb: int = 100

    model_config = {"env_prefix": "STORAGE_"}


class LLMSettings(BaseSettings):
    default_provider: str = "ollama"
    default_model: str = "llama3.2"
    ollama_base_url: str = "http://localhost:11434"
    default_temperature: float = 0.7
    default_max_tokens: int = 4096
    request_timeout: int = 120

    model_config = {"env_prefix": "LLM_"}


class EmbeddingSettings(BaseSettings):
    default_provider: str = "ollama"
    default_model: str = "nomic-embed-text"
    dimensions: int = 768
    batch_size: int = 32

    model_config = {"env_prefix": "EMBEDDING_"}


class AuthSettings(BaseSettings):
    secret_key: str = "CHANGE-ME-IN-PRODUCTION"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    issuer: str = "ai-platform"

    model_config = {"env_prefix": "AUTH_"}


class AppSettings(BaseSettings):
    app_name: str = "Conversational AI Platform"
    app_version: str = "0.1.0"
    debug: bool = False
    log_level: str = "INFO"
    log_format: str = "json"
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]
    api_prefix: str = "/api/v1"
    workers: int = 4

    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    rabbitmq: RabbitMQSettings = Field(default_factory=RabbitMQSettings)
    qdrant: QdrantSettings = Field(default_factory=QdrantSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    embedding: EmbeddingSettings = Field(default_factory=EmbeddingSettings)
    auth: AuthSettings = Field(default_factory=AuthSettings)

    model_config = {"env_prefix": "APP_"}


def get_settings() -> AppSettings:
    return AppSettings()
