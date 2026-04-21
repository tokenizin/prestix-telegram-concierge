"""Prestix Concierge Bot - Prestix API Client"""
import httpx
import structlog
from .config import get_config
from .types import MintResponse, ToolDispatchResult, LinkChallengeResponse

log = structlog.get_logger()


class PrestixClient:
    def __init__(self, token: str, base_url: str | None = None):
        self.config = get_config()
        self.token = token
        self.base_url = (base_url or self.config.prestix_api_base).rstrip("/")
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                },
                timeout=60.0,
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def mint_realtime_token(
        self,
        telegram_user_id: str,
        telegram_chat_id: str,
        voice: str | None = None,
        topic: str = "general",
        mode: str = "general",
        language: str | None = None,
        persona: str | None = None,
        use_tokenizin: bool = False,
    ) -> MintResponse:
        """Mint an OpenAI Realtime session token."""
        client = await self._get_client()
        
        headers = {
            "Authorization": f"Bearer {self.token}",
            "X-Telegram-User-Id": telegram_user_id,
            "X-Telegram-Chat-Id": telegram_chat_id,
        }

        body: dict = {
            "topic": topic,
            "mode": mode,
            "useTokenizin": use_tokenizin,
        }
        
        if voice:
            body["voice"] = voice
        if language:
            body["language"] = language
        if persona:
            body["persona"] = persona

        url = f"{self.base_url}/api/voice/bot/realtime-token"
        
        try:
            response = await client.post(url, json=body, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            if data.get("success"):
                return MintResponse(**data)
            else:
                return MintResponse(
                    success=False,
                    token="",
                    sessionId="",
                    model="",
                    voice="",
                    error=data.get("error", "Unknown error")
                )
        except httpx.HTTPStatusError as e:
            log.error("mint_realtime_token.http_error", status=e.response.status_code, detail=e.response.text)
            return MintResponse(
                success=False,
                token="",
                sessionId="",
                model="",
                voice="",
                error=f"HTTP {e.response.status_code}"
            )
        except Exception as e:
            log.error("mint_realtime_token.error", error=str(e))
            return MintResponse(
                success=False,
                token="",
                sessionId="",
                model="",
                voice="",
                error=str(e)
            )

    async def dispatch_tool(
        self,
        telegram_user_id: str,
        telegram_chat_id: str,
        name: str,
        arguments_json: str,
        conversation_id: str | None = None,
    ) -> ToolDispatchResult:
        """Dispatch a tool call to Prestix."""
        client = await self._get_client()
        
        headers = {
            "Authorization": f"Bearer {self.token}",
            "X-Telegram-User-Id": telegram_user_id,
            "X-Telegram-Chat-Id": telegram_chat_id,
        }

        body: dict = {
            "name": name,
            "argumentsJson": arguments_json,
        }
        
        if conversation_id:
            body["conversationId"] = conversation_id

        url = f"{self.base_url}/api/voice/bot/tool-dispatch"
        
        try:
            response = await client.post(url, json=body, headers=headers)
            response.raise_for_status()
            return ToolDispatchResult(**response.json())
        except Exception as e:
            log.error("dispatch_tool.error", error=str(e))
            return ToolDispatchResult(success=False, output="", error=str(e))

    async def start_link_challenge(
        self,
        telegram_user_id: str,
        telegram_chat_id: str,
    ) -> LinkChallengeResponse:
        """Start a Telegram account linking flow."""
        client = await self._get_client()
        
        headers = {
            "Authorization": f"Bearer {self.token}",
            "X-Telegram-User-Id": telegram_user_id,
            "X-Telegram-Chat-Id": telegram_chat_id,
        }

        url = f"{self.base_url}/api/auth/telegram/link-start"
        
        try:
            response = await client.post(url, json={}, headers=headers)
            response.raise_for_status()
            return LinkChallengeResponse(**response.json())
        except Exception as e:
            log.error("start_link_challenge.error", error=str(e))
            return LinkChallengeResponse(success=False, error=str(e))

    async def confirm_link(
        self,
        code: str,
    ) -> dict:
        """Confirm a Telegram account link (member side - requires cookie auth)."""
        # This is called from the web page, not the bot
        client = await self._get_client()
        url = f"{self.base_url}/api/auth/telegram/link-confirm"
        
        try:
            response = await client.post(url, json={"code": code})
            response.raise_for_status()
            return response.json()
        except Exception as e:
            log.error("confirm_link.error", error=str(e))
            return {"success": False, "error": str(e)}


async def create_client() -> PrestixClient:
    """Factory to create a Prestix client."""
    config = get_config()
    return PrestixClient(
        token=config.prestix_bot_service_token,
        base_url=config.prestix_base_url,
    )
