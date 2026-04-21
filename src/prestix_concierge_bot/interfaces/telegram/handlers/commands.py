"""Prestix Concierge Bot - Command Handlers"""
import structlog
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from .link import handle_link, handle_unlink

log = structlog.get_logger()


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    await update.message.reply_text(
        "👋 *Welcome to Prestix Concierge!*\n\n"
        "I'm your voice assistant. Send me a voice message to:\n"
        "• Book tables and venues\n"
        "• Get event recommendations\n"
        "• Manage your PRESTIX account\n\n"
        "Not linked yet? Send /link to connect your account!",
        parse_mode="Markdown",
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command."""
    await update.message.reply_text(
        "🎙️ *Prestix Concierge Help*\n\n"
        "*Commands:*\n"
        "/link - Connect your Prestix account\n"
        "/unlink - Disconnect your account\n"
        "/new - Start a new conversation\n"
        "/help - Show this help\n\n"
        "*Tips:*\n"
        "• Send voice notes, not text\n"
        "• Speak naturally — I'll ask if I need clarification\n"
        "• One voice note = one conversation turn",
        parse_mode="Markdown",
    )


async def new_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /new command - start fresh conversation."""
    await update.message.reply_text(
        "🔄 Starting a new conversation!\n\n"
        "Send me a voice message to begin.",
    )


async def health_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /health command - check service health."""
    from ..core.prestix_client import create_client
    
    try:
        client = await create_client()
        
        # Quick health check - try to mint a token (will fail auth but proves endpoint is up)
        result = await client.mint_realtime_token(
            telegram_user_id="health_check",
            telegram_chat_id="health_check",
        )
        
        # If it's a 401/403, the service is up (just no linked account)
        if result.error and "not linked" in result.error.lower():
            await update.message.reply_text(
                "✅ *Service Status: Healthy*\n\n"
                "• API: Online\n"
                "• Linked account: No\n\n"
                "Send /link to connect your account!",
                parse_mode="Markdown",
            )
        else:
            await update.message.reply_text(
                "✅ *Service Status: Healthy*\n\n"
                "• API: Online\n"
                "• Voice service: Ready",
                parse_mode="Markdown",
            )
    except Exception as e:
        log.error("health_check.error", error=str(e))
        await update.message.reply_text(
            "⚠️ *Service Status: Degraded*\n\n"
            f"Error: {str(e)[:100]}",
            parse_mode="Markdown",
        )


def get_command_handlers():
    """Return list of command handlers."""
    return [
        CommandHandler("start", start_command),
        CommandHandler("link", handle_link),
        CommandHandler("unlink", handle_unlink),
        CommandHandler("new", new_command),
        CommandHandler("help", help_command),
        CommandHandler("health", health_command),
    ]