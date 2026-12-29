from pathlib import Path
import asyncio
import json
import sys
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


def decode_tool_result(result):

    if getattr(result, "isError", False):
        raise RuntimeError("MCP tool invocation failed.")

    structured = getattr(
        result,
        "structuredContent",
        None
    )

    if isinstance(structured, dict):
        return structured

    for item in result.content:

        if getattr(item, "type", None) == "text":

            try:
                return json.loads(item.text)

            except json.JSONDecodeError:
                continue

    raise RuntimeError(
        "MCP tool did not return structured JSON."
    )


class CommerceIQMCPClient:

    def __init__(self):

        subprocess_env = {
            key: os.environ[key]
            for key in (
                "POSTGRES_HOST",
                "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_SSLMODE",
                "AI_DB_USER", "AI_DB_PASSWORD"
            )
            if key in os.environ
        }

        self.parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "src.ai.mcp_server"],
            cwd=str(ROOT),
            env=subprocess_env
        )

    async def call_tool_async(
        self,
        name,
        arguments=None
    ):

        async with stdio_client(
            self.parameters
        ) as (read, write):

            async with ClientSession(
                read,
                write
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    name,
                    arguments or {}
                )

                return decode_tool_result(result)

    def call_tool(
        self,
        name,
        arguments=None
    ):

        return asyncio.run(
            asyncio.wait_for(
                self.call_tool_async(
                    name,
                    arguments
                ),
                timeout=60
            )
        )
