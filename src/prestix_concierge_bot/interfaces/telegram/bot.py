"""Prestix Concierge Bot - Main Application"""
import asyncio
import logging
import structlog
from telegram.ext import Application, MessageHandler, filters
from .handlers.commands import get_command_handlers
from .handlers.voice import handle_voice
from .handlers.text import handle_text

structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
)

log = structlog.get_logger()


async def create_app(token: str) -> Application:
    """Create and configure the Telegram bot application."""
    app = Application.builder().token(token).build()
    
    # Add command handlers
    for handler in get_command_handlers():
        app.add_handler(handler)
    
    # Add voice handler (priority over text)
    app.add_handler(
        MessageHandler(filters.VOICE, handle_voice),
        group=1,
    )
    
    # Add text handler (fallback)
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text),
        group=2,
    )
    
    return app


async def run_bot(token: str) -> None:
    """Run the bot."""
    log.info("starting_bot", token_prefix=token[:10] + "...")
    
    app = await create_app(token)
    
    # Start polling
    await app.run_polling(
        allowed_updates=["message"],
        close_loop=False,
    )


def main():
    """Entry point."""
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN not set")
    
    logging.basicConfig(level=logging.INFO)
    
    try:
        asyncio.run(run_bot(token))
    except KeyboardInterrupt:
        log.info("bot_shutdown")


if __name__ == "__main__":
    main()