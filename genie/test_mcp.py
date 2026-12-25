import asyncio
from getpass import getpass

from genie.agent import mcp_session, call_agent_tool


async def main():
    token = getpass("Paste your access token: ").strip()
    async with mcp_session(token) as session:
        result = await call_agent_tool(session, "view_cart", {})
        for item in result.content:
            if item.type == "text":
                print(item.text)


if __name__ == "__main__":
    asyncio.run(main())