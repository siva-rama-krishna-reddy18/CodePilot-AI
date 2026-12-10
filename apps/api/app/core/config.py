from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    database_url: str = "postgresql+asyncpg://codepilot:codepilot@localhost:5432/codepilot"
    database_url_sync: str = "postgresql://codepilot:codepilot@localhost:5432/codepilot"
    redis_url: str = "redis://localhost:6379/0"
    upstash_redis_rest_url: str = ""
    upstash_redis_rest_token: str = ""

    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 60

    github_app_id: str = ""
    github_app_private_key_path: str = ""
    github_app_private_key: str = ""
    github_app_webhook_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""

    anthropic_api_key: str = ""
    llm_provider: str = "anthropic"
    llm_model: str = "claude-haiku-5-5"

    frontend_url: str = "http://localhost:5173"
    cors_origins: list[str] = ["http://localhost:5173"]

    sandbox_timeout_seconds: int = 120
    sandbox_memory_limit: str = "512m"
    sandbox_cpu_limit: float = 1.0

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
