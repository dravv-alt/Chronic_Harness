"""Protocol-only stdout. No patient information in transport logs."""
import logging
from mcp.server.stdio import stdio_server
from ..mcp_server import host


async def serve_mcp():
    logging.disable(logging.CRITICAL)
    async with host() as server, stdio_server() as (incoming, outgoing):
        await server.run(incoming, outgoing, server.create_initialization_options())
