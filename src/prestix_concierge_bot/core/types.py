"""Prestix Concierge Bot - Core Types"""
from pydantic import BaseModel
from typing import Literal


class MintResponse(BaseModel):
    success: bool
    token: str
    expiresAt: str | None = None
    sessionId: str
    model: str
    voice: str
    primaryLanguage: str = "en"
    greetingFirstName: str = ""
    greetingRoleLabel: str = ""
    persona: str = ""
    assistantModeId: str = ""
    realtimeApiSurface: str = "ga"
    instructionUtf8Bytes: int = 0
    voiceProvider: Literal["openaiRealtime", "conciergeWeb25"] = "openaiRealtime"
    error: str | None = None


class ToolDispatchInput(BaseModel):
    name: str
    argumentsJson: str
    conversationId: str | None = None


class ToolDispatchResult(BaseModel):
    success: bool
    output: str
    error: str | None = None


class LinkChallengeResponse(BaseModel):
    success: bool
    code: str | None = None
    url: str | None = None
    expiresAt: str | None = None
    action: Literal["link", "unlink"] = "link"
    error: str | None = None


class RealtimeTurnState(BaseModel):
    session_id: str
    telegram_user_id: str
    telegram_chat_id: str
    is_linked: bool = False
    pending_voice: str | None = None