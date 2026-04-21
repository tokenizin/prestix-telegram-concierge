"""Prestix Concierge Bot - Configuration"""
from pydantic import BaseModel
from functools import lru_cache
import os
from dotenv import load_dotenv

load_dotenv()


class Config(BaseModel):
    prestix_bot_service_token: str
    prestix_base_url: str
    openai_api_key: str | None = None
    telegram_bot_token: str
    voice_sample_rate: int = 24000
    max_audio_chunk_size: int = 8192
    realtime_timeout: int = 55
    max_retries: int = 2

    @property
    def prestix_api_base(self) -> str:
        return self.prestix_base_url.rstrip("/")

    @property
    def mint_url(self) -> str:
        return f"{self.prestix_api_base}/api/voice/bot/realtime-token"

    @property
    def tool_dispatch_url(self) -> str:
        return f"{self.prestix_api_base}/api/voice/bot/tool-dispatch"

    @property
    def link_start_url(self) -> str:
        return f"{self.prestix_api_base}/api/auth/telegram/link-start"


@lru_cache
def get_config() -> Config:
    return Config(
        prestix_bot_service_token=os.getenv("PRESTIX_BOT_SERVICE_TOKEN", ""),
        prestix_base_url=os.getenv("PRESTIX_BOT_BASE_URL", "https://prestix.vip"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
    )
