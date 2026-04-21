# Prestix Telegram Concierge Bot

Bridges Telegram voice messages to Prestix's OpenAI Realtime pipeline. Standalone Python service (KoroMind fork).

## Architecture

```
Telegram User → Voice Note → Bot Service → Prestix API (mint) → OpenAI Realtime WS → Bot → Voice Reply
                                        ↓
                                  Tool Dispatch → Prestix API → function_call_output
```

## Setup

```bash
# Install dependencies
uv sync

# Copy env
cp .env.example .env
# Edit .env with your tokens

# Run locally
uv run python -m prestix_concierge_bot.interfaces.telegram.bot

# Or with Docker
docker compose up
```

## Environment Variables

| Variable | Description |
|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | Telegram bot token from @BotFather |
| `PRESTIX_BOT_SERVICE_TOKEN` | Secret token for bot→Prestix auth |
| `PRESTIX_BOT_BASE_URL` | Prestix API base URL |
| `OPENAI_API_KEY` | OpenAI API key (optional) |

## Commands

| Command | Description |
|---------|-------------|
| `/link` | Link Telegram account to Prestix |
| `/unlink` | Unlink account |
| `/new` | Start new conversation |
| `/help` | Show help |
| `/health` | Check service health |

## Development

```bash
# Type check
mypy src/

# Lint
ruff check src/

# Test
pytest
```