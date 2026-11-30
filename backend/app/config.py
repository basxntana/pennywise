from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://localhost/pennywise"
    jwt_secret: str
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    cors_origins: list[str] = ["http://localhost:5173"]
    rate_limit_enabled: bool = True
    # Refresh cookie is Secure by default; set false only for plain-HTTP hosts other than localhost.
    cookie_secure: bool = True


settings = Settings()
