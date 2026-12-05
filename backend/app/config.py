from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./prb.db"
    admin_token: str = "change-me-please"
    at_api_key: str = ""
    at_username: str = ""
    at_shortcode: str = "*384*XXXXX#"

settings = Settings()