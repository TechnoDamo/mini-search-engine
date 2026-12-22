"""Validated configuration: environment overrides dotenv, TOML and defaults.

Settings are loaded from config.toml, .env, and process environment (in order
of increasing precedence). All validated fields use Pydantic; unknown sections
or values raise an error at startup. The legacy SEARCH_API_URL environment
variable is consumed only by the CLI HTTP client.
"""

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigSection(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ServerSettings(ConfigSection):
    host: Literal["127.0.0.1"] = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["critical", "error", "warning", "info", "debug"] = "info"


class StorageSettings(ConfigSection):
    busy_timeout_ms: int = Field(default=5000, ge=1, le=60000)


class DocumentSettings(ConfigSection):
    max_upload_bytes: int = Field(default=20000000, ge=1, le=100000000)


class OperationSettings(ConfigSection):
    queue_capacity: int = Field(default=50, ge=1)
    poll_seconds: float = Field(default=1, gt=0, le=60)


class CrawlerSettings(ConfigSection):
    timeout_seconds: float = Field(default=30, gt=0)
    max_response_bytes: int = Field(default=2000000, ge=1)
    max_redirects: int = Field(default=5, ge=0, le=20)
    max_pages: int = Field(default=1000, ge=1)
    max_depth: int = Field(default=8, ge=0)
    concurrency: int = Field(default=5, ge=1, le=50)


class CLISettings(ConfigSection):
    api_url: str = "http://127.0.0.1:8000"
    timeout_seconds: float = Field(default=30, gt=0)


class Ranking(ConfigSection):
    model_config = ConfigDict(allow_inf_nan=False)
    k1: float = Field(default=1.2, gt=0)
    b: float = Field(default=0.75, ge=0, le=1)
    snippet_chars: int = Field(default=250, ge=1)


class LLMSettings(ConfigSection):
    enabled: bool = True
    max_concurrent_requests: int = Field(default=2, ge=1)
    provider: Literal["routerai"] = "routerai"
    interface: Literal["openai"] = "openai"
    base_url: str = ""
    model: str = ""
    api_key_env: Literal["ROUTERAI_API_KEY"] = "ROUTERAI_API_KEY"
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
    server: ServerSettings = Field(default_factory=ServerSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    documents: DocumentSettings = Field(default_factory=DocumentSettings)
    operations: OperationSettings = Field(default_factory=OperationSettings)
    crawler: CrawlerSettings = Field(default_factory=CrawlerSettings)
    cli: CLISettings = Field(default_factory=CLISettings)
    ranking: Ranking = Field(default_factory=Ranking)
    llm: LLMSettings = Field(default_factory=LLMSettings)


def load_settings(path: Path = Path("config.toml")) -> Settings:
    """Merge configuration without letting TOML override local environment values."""
    import os

    from dotenv import dotenv_values

    values = tomllib.loads(path.read_text()) if path.exists() else {}
    environment = {**dotenv_values(".env"), **os.environ}
    for key, value in environment.items():
        if key == "SEARCH_API_URL":
            continue  # Legacy CLI-only override, consumed by the HTTP client.
        if key.startswith("SEARCH_") and value is not None:
            parts = key[7:].lower().split("__")
            target = values
            for part in parts[:-1]:
                target = target.setdefault(part, {})
            target[parts[-1]] = value
    unknown = set(values) - set(Settings.model_fields)
    if unknown:
        raise ValueError("Unknown configuration fields: " + ", ".join(sorted(unknown)))
    return Settings(**values)
