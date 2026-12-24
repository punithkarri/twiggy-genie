"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "Twiggy Genie"

    # Security
    secret_key: str = Field(
        default="dev-only-change-in-production-twiggy-genie-secret-key-2026",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # Database
    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'twiggy_genie.db').as_posix()}"

    # Transparent pricing policy (per project decision: ₹0 delivery, 0% tax)
    delivery_fee: Decimal = Decimal("0.00")
    tax_rate: Decimal = Decimal("0.00")

    # Guardrails & confirmation
    confirmation_ttl_seconds: int = 600
    high_value_threshold: Decimal = Decimal("2000.00")

    # Order lifecycle simulator thresholds (seconds since placed_at)
    sim_accepted_after_seconds: int = 15
    sim_preparing_after_seconds: int = 35
    sim_out_for_delivery_after_seconds: int = 65
    sim_delivered_after_seconds: int = 105

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Gemini AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Internal MCP URL for the Genie Web Agent & explicit DNS rebinding trusted hosts
    mcp_server_url: str = "http://127.0.0.1:8000/mcp"
    mcp_allowed_hosts: str = ""

    # Rate limits (requests / minute / IP)
    rate_limit_eval_token_per_min: int = 60
    rate_limit_auth_per_min: int = 30
    rate_limit_chat_per_min: int = 40

    # Dataset path
    dataset_dir: Path = PROJECT_ROOT / "data" / "twiggy_genie_v1" / "twiggy_genie_v1"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def normalized_database_url(self) -> str:
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def is_sqlite(self) -> bool:
        return self.normalized_database_url.startswith("sqlite")

    @property
    def mcp_trusted_hosts(self) -> List[str]:
        """Explicit Host allowlist for MCP DNS rebinding protection."""
        from urllib.parse import urlparse

        hosts: list[str] = [
            "127.0.0.1",
            "127.0.0.1:*",
            "localhost",
            "localhost:*",
            "testserver",
        ]
        # Automatically trust hostname configured in MCP_SERVER_URL
        if self.mcp_server_url:
            parsed = urlparse(self.mcp_server_url.strip())
            if parsed.hostname:
                hosts.append(parsed.hostname)
                hosts.append(f"{parsed.hostname}:*")
        # Automatically trust Render's injected external hostname (when running on Render)
        render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
        if render_host:
            hosts.append(render_host)
            hosts.append(f"{render_host}:*")
        # Allow any additional explicitly configured hosts (comma-separated)
        for item in self.mcp_allowed_hosts.split(","):
            h = item.strip()
            if h:
                hosts.append(h)
        # Preserve order while deduplicating
        return list(dict.fromkeys(hosts))

    @property
    def gemini_configured(self) -> bool:
        key = self.gemini_api_key.strip()
        return bool(key) and not key.startswith("your-gemini-api-key")


@lru_cache
def get_settings() -> Settings:
    return Settings()
