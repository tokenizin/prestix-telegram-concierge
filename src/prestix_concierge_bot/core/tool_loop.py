"""Prestix Concierge Bot - Tool Loop

Handles the function_call -> dispatch -> function_call_output cycle
for OpenAI Realtime API tool calls.
"""
import json
import structlog
from .prestix_client import PrestixClient

log = structlog.get_logger()


async def dispatch_tool(
    client: PrestixClient,
    telegram_user_id: str,
    telegram_chat_id: str,
    name: str,
    arguments_json: str,
    conversation_id: str | None = None,
) -> tuple[bool, str]:
    """Dispatch a tool call to Prestix and return the result JSON.
    
    Args:
        client: Prestix API client
        telegram_user_id: Telegram user ID
        telegram_chat_id: Telegram chat ID
        name: Tool name
        arguments_json: JSON string of arguments
        conversation_id: Optional conversation ID
    
    Returns:
        Tuple of (success, result_json_string)
    """
    result = await client.dispatch_tool(
        telegram_user_id=telegram_user_id,
        telegram_chat_id=telegram_chat_id,
        name=name,
        arguments_json=arguments_json,
        conversation_id=conversation_id,
    )
    
    if result.success:
        return True, result.output
    
    # Parse error from output
    try:
        error_data = json.loads(result.output)
        error_msg = error_data.get("error", "Tool execution failed")
    except (json.JSONDecodeError, TypeError):
        error_msg = result.error or "Tool execution failed"
    
    return False, json.dumps({
        "success": False,
        "error": error_msg,
    })


async def handle_tool_calls(
    client: PrestixClient,
    telegram_user_id: str,
    telegram_chat_id: str,
    tool_calls: list[tuple[str, str]],
    conversation_id: str | None = None,
) -> list[tuple[str, bool, str]]:
    """Handle a list of tool calls.
    
    Args:
        client: Prestix API client
        telegram_user_id: Telegram user ID
        telegram_chat_id: Telegram chat ID
        tool_calls: List of (name, arguments_json) tuples
        conversation_id: Optional conversation ID
    
    Returns:
        List of (name, success, result_json) tuples
    """
    results: list[tuple[str, bool, str]] = []
    
    for tool_name, tool_args in tool_calls:
        try:
            success, result_json = await dispatch_tool(
                client=client,
                telegram_user_id=telegram_user_id,
                telegram_chat_id=telegram_chat_id,
                name=tool_name,
                arguments_json=tool_args,
                conversation_id=conversation_id,
            )
            results.append((tool_name, success, result_json))
        except Exception as e:
            log.error("handle_tool_call.error", name=tool_name, error=str(e))
            results.append((
                tool_name,
                False,
                json.dumps({"success": False, "error": str(e)}),
            ))
    
    return results