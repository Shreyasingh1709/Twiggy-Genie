import os
import httpx
from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

MCP_URL = f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp"

# Tools the model may use without placing an order.
AGENT_TOOLS = {
    "search_restaurants",
    "get_menu",
    "view_cart",
    "add_to_cart",
    "update_cart_item",
    "remove_cart_item",
    "preview_order",
    "track_order",
}


@asynccontextmanager
async def mcp_session(token: str = ""):
    token = token.strip()
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    async with httpx.AsyncClient(headers=headers) as client:
        async with streamable_http_client(
            MCP_URL, http_client=client
        ) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
                
async def call_agent_tool(
    session: ClientSession, name: str, arguments: dict
):
    if name not in AGENT_TOOLS:
        raise ValueError(f"Tool not allowed: {name}")

    result = await session.call_tool(name, arguments=arguments)
    if result.isError:
        raise RuntimeError(
            " ".join(
                item.text for item in result.content
                if item.type == "text"
            )
        )
    return result


async def place_approved_order(
    session: ClientSession,
    preview: dict,
    *,
    approved: bool,
    high_value_approved: bool = False,
):
    if not approved:
        raise ValueError("Explicit order approval is required.")

    total = float(preview["total"])
    if preview["requires_high_value_confirmation"] and not high_value_approved:
        raise ValueError("Explicit high-value approval is required.")

    arguments = {"confirmation_id": preview["confirmation_id"]}
    if preview["requires_high_value_confirmation"]:
        arguments["high_value_confirmed_total"] = total

    result = await session.call_tool("place_order", arguments=arguments)
    if result.isError:
        raise RuntimeError(
            " ".join(
                item.text for item in result.content
                if item.type == "text"
            )
        )
    return result