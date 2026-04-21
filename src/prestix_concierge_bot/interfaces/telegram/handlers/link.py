"""Prestix Concierge Bot - Link Handler"""
import structlog
from telegram import Update
from telegram.ext import ContextTypes
from ..core.prestix_client import create_client

log = structlog.get_logger()


async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /link command - start account linking flow."""
    user_id = str(update.message.from_user.id)
    chat_id = str(update.message.chat_id)
    
    try:
        client = await create_client()
        
        # Start link challenge
        result = await client.start_link_challenge(user_id, chat_id)
        
        if not result.success:
            await update.message.reply_text(
                f"Sorry, couldn't start linking: {result.error}",
            )
            return
        
        await update.message.reply_text(
            f"🔗 *Link your Prestix account*\n\n"
            f"1. Open this link while signed into Prestix:\n"
            f"{result.url}\n\n"
            f"2. Click \"Confirm\" to link your account\n\n"
            f"_This link expires in 5 minutes._",
            parse_mode="Markdown",
        )
        
    except Exception as e:
        log.error("link.error", error=str(e))
        await update.message.reply_text(
            "Sorry, something went wrong. Please try again later.",
        )
    finally:
        await client.close()


async def handle_unlink(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /unlink command - unlink Telegram account."""
    try:
        client = await create_client()
        chat_id = str(update.message.chat_id)
        user_id = str(update.message.from_user.id)
        
        # Note: Full unlink requires the member to confirm via the web page
        # For now, provide instructions to unlink via hub
        base_url = client.config.prestix_base_url
        await update.message.reply_text(
            f"To unlink your Telegram account:\n\n"
            f"1. Go to {base_url}/hub/me\n"
            f"2. Find \"Telegram\" in connected accounts\n"
            f"3. Click \"Unlink\"\n\n"
            f"Or send /link again to create a new link.",
        )
        
    except Exception as e:
        log.error("unlink.error", error=str(e))
        await update.message.reply_text(
            "Sorry, something went wrong. Please try again later.",
        )
    finally:
        await client.close()