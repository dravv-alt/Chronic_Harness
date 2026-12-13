import asyncio
import json
import os
import subprocess
import sys
import time

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from chronic_preview.mcp_server import Worker
from chronic_preview.registry import TOOLS

args = dict(schema_version="1", idempotency_key="sdk", field="blood_pressure")
cmd = ["-m", "chronic_preview.stdio"]


def test_stdio():
    async def probe():
        params = StdioServerParameters(command=sys.executable, args=cmd,
                                      env={"PYTHONPATH": os.environ["PYTHONPATH"]})
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            ready = await client.initialize()
            assert ready.protocolVersion == "2025-11-25"
            names = [t.name for t in (await client.list_tools()).tools]
            assert set(names) == set(TOOLS)
            result = await client.call_tool("memory_get_visit_field", args)
            assert result.structuredContent["records"][0]["value"] == "118/76"
            print("SDK stdio", ready.protocolVersion, names, result.structuredContent)
            for tool, data in [("unknown", args), ("memory_get_visit_field",
                               dict(args, role="private-decoy"))]:
                error = await client.call_tool(tool, data)
                assert error.structuredContent["status"] == "INVALID"
                assert "private-decoy" not in str(error)
    asyncio.run(asyncio.wait_for(probe(), 60))


def test_negotiation_and_stdout():
    msg = dict(jsonrpc="2.0", id=1, method="initialize", params=dict(
        protocolVersion="unsupported", capabilities={}, clientInfo=dict(name="client", version="1")))
    out = subprocess.run([sys.executable, *cmd], input=json.dumps(msg)+"\n",
                         capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(out.stdout)["result"]["protocolVersion"] == "2025-11-25"


def test_timeout_and_cancel():
    async def probe():
        w = Worker(0.02)
        try:
            with pytest.raises(TimeoutError):
                await w.execute(time.sleep, 0.08)
            await asyncio.sleep(.1)
            pending = asyncio.create_task(w.execute(time.sleep, .08))
            await asyncio.sleep(.002)
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
            await asyncio.sleep(.1)
            assert await w.execute(int, "1") == 1
        finally:
            w.pool.shutdown()
    asyncio.run(probe())

@pytest.mark.parametrize("mode,expected", [
    ("denied", "RESTRICTED"), ("limit", "BUDGET_LIMITED"), ("injection", "UNVERIFIED")])
def test_launch_scope(mode, expected):
    async def probe():
        params = StdioServerParameters(command=sys.executable,
            args=["-m", "preview_tests.stdio.scoped", mode],
            env={"PYTHONPATH": os.environ["PYTHONPATH"]})
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            assert bool(tools) == (mode != "denied")
            result = await client.call_tool("memory_get_evidence", args)
            assert result.structuredContent["status"] == expected
            assert "private-decoy" not in str(result) and "120/85" not in str(result)
    asyncio.run(asyncio.wait_for(probe(), 60))
