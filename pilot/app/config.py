from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = Field(default="Agentic Cruise Search")
    ingest_interval_minutes: int = Field(default=60)
    hal_cruise_api_url: str = Field(default="https://www.hollandamerica.com/search/halcruisesearch")
    crawl_base_url: str = Field(default="https://www.hollandamerica.com/en/us")
    enable_external_ingest: bool = Field(default=False)
    enable_crawl: bool = Field(default=False)


settings = Settings()
