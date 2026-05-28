from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # PackyAPI / LLM
    openai_api_key: str = ""
    openai_base_url: str = "https://www.packyapi.com/v1"
    chat_model: str = "deepseek-v4-pro"
    flash_model: str = "deepseek-v4-flash"
    default_model: str = "deepseek-v4-pro"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/app.db"
    business_db_path: str = "./data/business.db"

    # Auth
    auth_username: str = "admin"
    auth_password: str = "changeme"
    jwt_secret: str = "change-me-in-production-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7  # 7 天

    # CORS
    cors_origins: str = "http://localhost:5173"

    # NL2SQL
    nl2sql_history_limit: int = 20  # 多轮最多载入的历史消息条数

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def llm_configured(self) -> bool:
        return bool(self.openai_api_key.strip())

    def require_llm_configured(self) -> None:
        if not self.llm_configured:
            raise RuntimeError(
                "未配置 OPENAI_API_KEY。请复制 backend/.env.example 为 backend/.env "
                "并填入 PackyAPI 密钥（https://www.packyapi.com）。"
            )

    def resolve_model(self, model_id: str | None) -> str:
        if not model_id:
            return self.default_model
        return model_id


settings = Settings()
