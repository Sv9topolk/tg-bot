"""Конфигурация бота через переменные окружения (и .env локально)."""
from __future__ import annotations

import os
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    bot_token: str
    bot_mode: Literal["polling", "webhook"] = "polling"
    webhook_secret: str = ""
    port: int = 8080
    # На Render BASE_URL не задают — используется RENDER_EXTERNAL_URL.
    base_url: str = Field(default_factory=lambda: os.getenv("RENDER_EXTERNAL_URL", ""))
