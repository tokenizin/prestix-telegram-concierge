"""Prestix Concierge Bot - OpenAI Realtime WebSocket Bridge

Manages the lifecycle of an OpenAI Realtime API connection per voice note.
"""
import asyncio
import json
import websockets
import base64
import structlog
from typing import AsyncGenerator, Callable
from .prestix_client import PrestixClient
from .audio import stream_audio_chunks

log = structlog.get_logger()


class RealtimeBridge:
    """Manages a single OpenAI Realtime session."""
    
    def __init__(
        self,
        client: PrestixClient,
        telegram_user_id: str,
        telegram_chat_id: str,
    ):
        self.client = client
        self.telegram_user_id = telegram_user_id
        self.telegram_chat_id = telegram_chat_id
        self.ws: websockets.WebSocketClientProtocol | None = None
        self.token: str | None = None
        self.session_id: str | None = None
        self.model: str = "gpt-realtime"
        self._output_audio_buffer: bytearray = bytearray()
        self._running = False
        self._tool_call_buffer: str = ""
        self._current_tool_name: str | None = None
    
    async def connect(
        self,
        voice: str | None = None,
        topic: str = "general",
        mode: str = "general",
    ) -> dict:
        """Mint token and establish WebSocket connection."""
        # Step 1: Mint the session token
        mint_result = await self.client.mint_realtime_token(
            telegram_user_id=self.telegram_user_id,
            telegram_chat_id=self.telegram_chat_id,
            voice=voice,
            topic=topic,
            mode=mode,
        )
        
        if not mint_result.success:
            raise RuntimeError(f"Failed to mint token: {mint_result.error}")
        
        self.token = mint_result.token
        self.session_id = mint_result.sessionId
        self.model = mint_result.model
        
        # Determine WebSocket URL based on provider
        if mint_result.voiceProvider == "conciergeWeb25":
            ws_base = mint_result.tokenizin_base_url if hasattr(mint_result, 'tokenizin_base_url') else "wss://api.tokenizin.com/v1/realtime"
            ws_url = f"{ws_base}?model={self.model}"
        else:
            ws_url = "wss://api.openai.com/v1/realtime"
            # Use client_secrets for ga, beta for preview
            if mint_result.realtimeApiSurface == "beta_v1":
                ws_url += "-beta"
        
        # Step 2: Connect to WebSocket
        headers = {
            "Authorization": f"Bearer {self.token}",
        }
        
        if mint_result.voiceProvider != "conciergeWeb25":
            headers["OpenAI-Beta"] = "realtime=v1"
        
        try:
            self.ws = await websockets.connect(ws_url, extra_headers=headers)
            self._running = True
            log.info("realtime_bridge.connected", session_id=self.session_id)
        except Exception as e:
            log.error("realtime_bridge.connect_error", error=str(e))
            raise RuntimeError(f"Failed to connect to Realtime API: {e}")
        
        return {
            "greetingFirstName": mint_result.greetingFirstName,
            "greetingRoleLabel": mint_result.greetingRoleLabel,
            "voiceProvider": mint_result.voiceProvider,
        }
    
    async def send_audio(self, pcm_data: bytes) -> None:
        """Stream PCM audio to the Realtime API."""
        if not self.ws:
            raise RuntimeError("Not connected")
        
        # First, append the audio to input buffer
        await self.ws.send(json.dumps({
            "type": "input_audio_buffer.append",
            "audio": base64.b64encode(pcm_data).decode(),
        }))
        
        # Then commit
        await self.ws.send(json.dumps({
            "type": "input_audio_buffer.commit",
        }))
        
        # Trigger response generation
        await self.ws.send(json.dumps({
            "type": "response.create",
            "response": {
                "modalities": ["audio", "text"],
            },
        }))
    
    async def receive_events(self) -> AsyncGenerator[dict, None]:
        """Yield events from the Realtime WebSocket."""
        if not self.ws:
            raise RuntimeError("Not connected")
        
        while self._running:
            try:
                message = await self.ws.recv()
                event = json.loads(message)
                yield event
                
                # Check for done
                if event.get("type") == "response.done":
                    break
                    
            except websockets.ConnectionClosed:
                log.info("realtime_bridge.closed")
                break
            except Exception as e:
                log.error("realtime_bridge.receive_error", error=str(e))
                break
    
    async def handle_events(
        self,
        on_audio_delta: Callable[[bytes], None] | None = None,
        on_text: Callable[[str], None] | None = None,
        on_tool_call: Callable[[str, str], None] | None = None,
        on_transcript: Callable[[str], None] | None = None,
    ) -> dict:
        """Process events and invoke callbacks.
        
        Returns:
            Dict with output_audio, text, tool_calls, transcript
        """
        output_audio = bytearray()
        text_output = ""
        tool_calls: list[tuple[str, str]] = []
        transcript = ""
        
        async for event in self.receive_events():
            event_type = event.get("type", "")
            
            # Audio delta - accumulate output audio
            if event_type == "response.audio.delta":
                if "audio" in event:
                    audio_bytes = base64.b64decode(event["audio"])
                    output_audio.extend(audio_bytes)
                    if on_audio_delta:
                        await on_audio_delta(audio_bytes)
            
            # Text delta
            elif event_type == "response.text.delta":
                if "text" in event:
                    text_output += event["text"]
                    if on_text:
                        await on_text(event["text"])
            
            # Transcript (when available)
            elif event_type == "response.audio_transcript.done":
                transcript = event.get("transcript", "")
                if on_transcript:
                    await on_transcript(transcript)
            
            # Function call - accumulate arguments
            elif event_type == "response.function_call_arguments.delta":
                self._tool_call_buffer += event.get("delta", {}).get("text", "")
                self._current_tool_name = event.get("call", {}).get("name", self._current_tool_name)
            
            # Function call done - full arguments received
            elif event_type == "response.function_call_arguments.done":
                tool_name = self._current_tool_name
                tool_args = self._tool_call_buffer
                
                if tool_name and tool_args:
                    tool_calls.append((tool_name, tool_args))
                    if on_tool_call:
                        await on_tool_call(tool_name, tool_args)
                
                self._tool_call_buffer = ""
                self._current_tool_name = None
            
            # Response done
            elif event_type == "response.done":
                break
        
        return {
            "output_audio": bytes(output_audio),
            "text": text_output,
            "tool_calls": tool_calls,
            "transcript": transcript,
        }
    
    async def send_tool_result(self, call_id: str, result: str) -> None:
        """Send function_call_output back to the model."""
        if not self.ws:
            raise RuntimeError("Not connected")
        
        await self.ws.send(json.dumps({
            "type": "conversation.item.create",
            "item": {
                "type": "function_call_output",
                "call_id": call_id,
                "output": result,
            },
        }))
        
        # Trigger new response
        await self.ws.send(json.dumps({
            "type": "response.create",
            "response": {
                "modalities": ["audio", "text"],
            },
        }))
    
    async def close(self) -> None:
        """Close the WebSocket connection."""
        self._running = False
        if self.ws:
            try:
                await self.ws.close()
            except Exception:
                pass
            self.ws = None
        log.info("realtime_bridge.disconnected", session_id=self.session_id)


async def run_voice_turn(
    client: PrestixClient,
    telegram_user_id: str,
    telegram_chat_id: str,
    pcm_audio: bytes,
    tool_dispatcher: Callable[[str, str], tuple[bool, str]],
) -> tuple[bytes, str, str]:
    """Run a complete voice turn: send audio, handle tool calls, return output.
    
    Args:
        client: Prestix API client
        telegram_user_id: Telegram user ID
        telegram_chat_id: Telegram chat ID
        pcm_audio: PCM16 audio bytes to send
        tool_dispatcher: Async function(name, args) -> (success, result_json)
    
    Returns:
        Tuple of (output_audio_bytes, text_output, transcript)
    """
    bridge = RealtimeBridge(client, telegram_user_id, telegram_chat_id)
    
    try:
        # Connect
        await bridge.connect()
        
        # Send audio
        await bridge.send_audio(pcm_audio)
        
        # Process events and handle tool calls in a loop
        max_tool_loops = 5
        tool_loop_count = 0
        
        while tool_loop_count < max_tool_loops:
            result = await bridge.handle_events()
            
            # Check if there are tool calls to dispatch
            if result["tool_calls"]:
                for tool_name, tool_args in result["tool_calls"]:
                    tool_loop_count += 1
                    
                    # Dispatch to Prestix
                    success, dispatch_result = await tool_dispatcher(tool_name, tool_args)
                    
                    # Send result back to model
                    await bridge.send_tool_result(f"call_{tool_loop_count}", dispatch_result)
                
                # Continue loop to handle model's response to tool results
                continue
            
            # No more tool calls, we're done
            break
        
        return result["output_audio"], result["text"], result["transcript"]
        
    finally:
        await bridge.close()
