from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    mongodb_uri: str = ""
    google_api_key: str = ""
    google_cloud_project: str = ""
    google_cloud_location: str = "us-central1"
    gemini_flash_model: str = "gemini-2.5-flash"
    gemini_pro_model: str = "gemini-2.5-pro"
    use_demo_fallback: bool = False
    use_mcp: bool = True
    use_adk: bool = True
    cors_origins: str = "http://localhost:3000"

    slack_bot_token: str = ""
    slack_signing_secret: str = ""
    slack_enabled: bool = False
    slack_team_id: str = ""

    # Observability only — when false, no routing trace writes or live graph API load.
    routing_live_enabled: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
