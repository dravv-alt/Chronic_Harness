import asyncio
import os
import sys
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.mark.parametrize("source",["samsung","google","apple"])
def test_fixture_client(source):
    async def run():
        server = StdioServerParameters(command=sys.executable,
            args=["-m","chronic_preview.stdio","--device-fixture",source],
            env={"PYTHONPATH":os.environ["PYTHONPATH"]})
        async with stdio_client(server) as (r,w), ClientSession(r,w) as client:
            await client.initialize()
            assert len((await client.list_tools()).tools) == 8
            status = await client.call_tool("device_get_sync_status",
                {"schema_version":"1","idempotency_key":"status"})
            assert "NO_LIVE_SYNC" in status.structuredContent["warnings"]
            result = await client.call_tool("device_read_measurements",
                {"schema_version":"1","idempotency_key":"read"})
            sample, = result.structuredContent["measurements"]
            assert sample["origin"] == "synthetic."+source
            assert sample["value"] == "5000" and sample["metric"] == "steps"
            print("Fixture stdio",sample["origin"],sample["metric"],sample["value"])
    asyncio.run(asyncio.wait_for(run(),60))
