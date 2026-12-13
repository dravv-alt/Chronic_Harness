"""Opt-in, synthetic-only Streamable HTTP probe. No LAN listener."""
import asyncio
from contextlib import asynccontextmanager
import secrets
import socket
import time

from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.datastructures import Headers
from starlette.responses import Response
import uvicorn

from ..mcp_server import host

VERSION = "2025-11-25"


class Endpoint:
    def __init__(self, manager, address):
        self.manager = manager
        self.address = address
        self.url = f"http://{address}/mcp"
        self.token = secrets.token_urlsafe(32)
        self.expires = time.monotonic() + 60
        self.remaining = 24

    def revoke(self):
        self.expires = 0

    async def __call__(self, scope, receive, send):
        h = Headers(scope=scope)
        if scope["path"] != "/mcp" or scope["query_string"] or scope["method"] != "POST":
            code = 404
        elif (scope["client"][0] != "127.0.0.1" or h.getlist("host") != [self.address]
              or h.getlist("origin") not in ([], ["http://" + self.address])):
            code = 403
        elif (len(h.getlist("authorization")) != 1 or time.monotonic() >= self.expires
              or not secrets.compare_digest(h["authorization"].encode(), ("Bearer "+self.token).encode())):
            code = 401
        elif h.getlist("mcp-protocol-version") != [VERSION]:
            code = 400
        elif self.remaining <= 0:
            code = 429
        else:
            self.remaining -= 1
            await self.manager.handle_request(scope, receive, send)
            return
        await Response(status_code=code)(scope, receive, send)


@asynccontextmanager
async def probe():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        address = "127.0.0.1:" + str(sock.getsockname()[1])
        async with host() as server:
            manager = StreamableHTTPSessionManager(server, stateless=True, json_response=True,
                max_request_body_size=8192, security_settings=TransportSecuritySettings(
                    allowed_hosts=[address], allowed_origins=["http://" + address]))
            endpoint = Endpoint(manager, address)
            async with manager.run():
                http = uvicorn.Server(uvicorn.Config(endpoint, lifespan="off", access_log=False,
                    log_config=None, proxy_headers=False, ws="none", timeout_graceful_shutdown=2))
                task = asyncio.create_task(http.serve(sockets=[sock]))
                try:
                    async with asyncio.timeout(5):
                        while not http.started:
                            if task.done():
                                await task
                                raise RuntimeError("loopback unavailable")
                            await asyncio.sleep(.01)
                    yield endpoint
                finally:
                    endpoint.revoke()
                    http.should_exit = True
                    await task
