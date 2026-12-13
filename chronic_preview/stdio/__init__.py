"""Protocol-only stdout. No patient information in transport logs."""
import logging
from mcp.server.stdio import stdio_server
from ..mcp_server import host, fixture_dispatcher
from ..devices.demo import connected
from ..registry import Dispatcher


async def serve_mcp(device=None):
    def factory():
        dispatch = fixture_dispatcher()
        if not device:
            return dispatch
        return Dispatcher(dispatch.reader, dispatch.request,
                          connection=connected(dispatch.reader.gateway,device))

    logging.disable(logging.CRITICAL)
    async with host(factory) as server, stdio_server() as (incoming, outgoing):
        await server.run(incoming, outgoing, server.create_initialization_options())
