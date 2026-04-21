"""Prestix Concierge Bot - Text Handler"""
import structlog
from telegram import Update
from telegram.ext import ContextTypes

log = structlog.get_logger()


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle incoming text messages.
    
    For now, text falls back to instructing user to use voice.
    Future: could integrate with text-based concierge.
    """
    text = update.message.text or ""
    user_id = str(update.message.from_user.id)
    
    # Ignore commands (handled separately)
    if text.startswith("/"):
        return
    
    await update.message.reply_text(
        "I'm a voice concierge — please send a voice message to talk with me!\n\n"
        "Your voice note will be transcribed and processed through Prestix's AI.\n\n"
        "Not linked yet? Send /link to connect your account.",
        reply_to_message_id=update.message.message_id,
    )