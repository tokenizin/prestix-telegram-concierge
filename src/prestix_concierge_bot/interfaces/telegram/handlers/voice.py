"""Prestix Concierge Bot - Voice Handler"""
import io
import structlog
import telegram
from telegram import Update, Voice
from telegram.ext import ContextTypes
from ..core.prestix_client import create_client
from ..core.realtime_bridge import RealtimeBridge
from ..core.audio import transcode_ogg_to_pcm16, prepare_voice_response
from ..core.tool_loop import dispatch_tool
from ..core.state import get_state_db

log = structlog.get_logger()


VOICE_COOLDOWN_SECONDS = 2
MAX_CONCURRENT_VOICE_TURNS = 3


_voice_locks: dict[int, bool] = {}


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle incoming voice notes."""
    voice: Voice | None = update.message.voice
    if not voice:
        return
    
    user_id = str(update.message.from_user.id)
    chat_id = str(update.message.chat_id)
    
    # Rate limiting
    lock_key = hash(f"{user_id}:voice")
    if _voice_locks.get(lock_key, False):
        await update.message.reply_text(
            "Please wait a moment before sending another voice message.",
            reply_to_message_id=update.message.message_id,
        )
        return
    
    _voice_locks[lock_key] = True
    
    try:
        # Check if user is linked
        client = await create_client()
        try:
            mint_check = await client.mint_realtime_token(user_id, chat_id)
            if not mint_check.success and "not linked" in (mint_check.error or "").lower():
                await update.message.reply_text(
                    "Your Telegram account isn't linked to Prestix yet.\n"
                    "Send /link to get started!",
                    reply_to_message_id=update.message.message_id,
                )
                return
        finally:
            await client.close()
        
        # Download voice file
        file = await context.bot.get_file(voice.file_id)
        
        # Download to bytes
        voice_bytes = await file.download_as_bytearray()
        
        # Convert OGG to PCM16
        try:
            pcm_audio = await transcode_ogg_to_pcm16(bytes(voice_bytes), sample_rate=24000)
        except Exception as e:
            log.error("voice.transcode_error", error=str(e))
            await update.message.reply_text(
                "Sorry, there was an issue processing your voice message. Please try again.",
                reply_to_message_id=update.message.message_id,
            )
            return
        
        # Acknowledge receipt
        status_msg = await update.message.reply_text(
            "🎙️ Processing your message...",
            reply_to_message_id=update.message.message_id,
        )
        
        try:
            # Create Prestix client
            client = await create_client()
            
            # Run the voice turn
            bridge = RealtimeBridge(client, user_id, chat_id)
            
            try:
                connect_info = await bridge.connect()
                
                # Send audio
                await bridge.send_audio(bytes(pcm_audio))
                
                # Process events with tool handling
                max_tool_loops = 5
                tool_loop_count = 0
                output_audio = bytearray()
                transcript_text = ""
                
                while tool_loop_count < max_tool_loops:
                    events_result = await bridge.handle_events()
                    
                    # Accumulate output audio
                    output_audio.extend(events_result["output_audio"])
                    transcript_text += events_result.get("transcript", "")
                    
                    # Handle tool calls
                    tool_calls = events_result.get("tool_calls", [])
                    if not tool_calls:
                        break
                    
                    for tool_name, tool_args in tool_calls:
                        tool_loop_count += 1
                        
                        # Dispatch tool
                        success, result_json = await dispatch_tool(
                            client=client,
                            telegram_user_id=user_id,
                            telegram_chat_id=chat_id,
                            name=tool_name,
                            arguments_json=tool_args,
                        )
                        
                        # Send result back to model
                        await bridge.send_tool_result(f"call_{tool_loop_count}", result_json)
                
                # Convert output audio to OGG
                if output_audio:
                    ogg_audio = await prepare_voice_response(bytes(output_audio))
                    
                    # Delete status message
                    await status_msg.delete()
                    
                    # Send voice response
                    await update.message.reply_voice(
                        voice=io.BytesIO(ogg_audio),
                        read_timeout=60,
                        write_timeout=60,
                    )
                
                # Also send transcript text for accessibility
                if transcript_text:
                    await update.message.reply_text(
                        f"📝 Transcript: {transcript_text[:500]}",
                        reply_to_message_id=update.message.message_id,
                    )
                    
            finally:
                await bridge.close()
                
        except Exception as e:
            log.error("voice.processing_error", error=str(e))
            await status_msg.edit_text(
                "Sorry, something went wrong. Please try again.",
            )
        finally:
            await client.close()
            
    finally:
        # Clear rate limit lock after cooldown
        import asyncio
        asyncio.get_event_loop().call_later(
            VOICE_COOLDOWN_SECONDS,
            lambda: _voice_locks.pop(lock_key, None),
        )