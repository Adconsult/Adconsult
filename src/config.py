from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://user:password@localhost:5432/adconsult"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"

    # Hunter.io
    hunter_api_key: str = ""

    # GMass
    gmass_api_key: str = ""
    gmass_from_email: str = ""

    # Scraping
    twogis_base_url: str = "https://catalog.api.2gis.com"
    scraper_delay_seconds: float = 2.0
    scraper_max_results_per_run: int = 100

    # Company info for outreach
    company_name: str = "AdConsult"
    company_product: str = "платформа для e-commerce бизнеса"
    company_sender_name: str = "Команда AdConsult"
    company_website: str = "https://adconsult.ru"

    # Logging
    log_level: str = "INFO"
    log_file: str = "logs/app.log"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_search_config(path: str = "config/search.yaml") -> dict:
    with open(Path(path)) as f:
        return yaml.safe_load(f)
