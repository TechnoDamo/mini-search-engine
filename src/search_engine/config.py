"""Validated configuration: environment overrides dotenv, TOML and defaults."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Ranking(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    k1: float = Field(default=1.2, gt=0)
    b: float = Field(default=0.75, ge=0, le=1)
    snippet_chars: int = Field(default=250, ge=1)


class LLMSettings(BaseModel):
    enabled: bool = True
    provider: str = "routerai"
    interface: str = "openai"
    base_url: str = ""
    model: str = ""
    api_key_env: str = "ROUTERAI_API_KEY"
    timeout: float = Field(default=30, gt=0)
    parameters: dict[str, object] = Field(default_factory=dict)
    top_k: int = Field(default=10, ge=1)
    max_context_tokens: int = Field(default=12000, ge=1)
    min_bm25_score: float = 0
    system_prompt_path: str = ""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SEARCH_", env_nested_delimiter="__", env_file=".env", extra="ignore"
    )
    database: Path = Path("data/search.sqlite3")
    ranking: Ranking = Field(default_factory=Ranking)
    llm: LLMSettings = Field(default_factory=LLMSettings)


def load_settings(path: Path = Path("config.toml")) -> Settings:
    """Merge configuration without letting TOML override local environment values."""
    import os

    from dotenv import dotenv_values

    values = tomllib.loads(path.read_text()) if path.exists() else {}
    environment = {**dotenv_values(".env"), **os.environ}
    for key, value in environment.items():
        if key.startswith("SEARCH_") and value is not None:
            parts = key[7:].lower().split("__")
            target = values
            for part in parts[:-1]:
                target = target.setdefault(part, {})
            target[parts[-1]] = value
    return Settings(**values)
