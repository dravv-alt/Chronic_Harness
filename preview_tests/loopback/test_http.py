import asyncio

import httpx

from chronic_preview.loopback import probe, VERSION


def test_loopback():
    async def exercise():
        async with probe() as listener, httpx.AsyncClient(trust_env=False, timeout=5) as client:
            headers = {"Authorization": "Bearer " + listener.token, "MCP-Protocol-Version": VERSION,
                       "Accept": "application/json, text/event-stream"}
            async def post(method, params, i, **extra):
                return await client.post(listener.url, headers=headers | extra,
                    json=dict(jsonrpc="2.0", id=i, method=method, params=params))
            init = await post("initialize", dict(protocolVersion=VERSION, capabilities={},
                              clientInfo=dict(name="probe", version="1")), 1)
            assert init.status_code == 200
            assert init.json()["result"]["protocolVersion"] == VERSION
            ack = await client.post(listener.url, headers=headers,
                json=dict(jsonrpc="2.0", method="notifications/initialized"))
            assert ack.status_code == 202
            listing = await post("tools/list", {}, 2)
            assert len(listing.json()["result"]["tools"]) == 6
            result = await post("tools/call", dict(name="memory_get_evidence", arguments=dict(
                schema_version="1", field="blood_pressure", idempotency_key="http")), 3)
            record = result.json()["result"]["structuredContent"]["records"][0]
            assert record["source"] == "bp1" and record["quote"] == "BP: 118/76 mmHg"
            print("loopback", VERSION, "tools 6", record)
            for change, code in [({"Origin": "http://other.invalid"}, 403),
                                 ({"Host": "other.invalid"}, 403),
                                 ({"Authorization": "Bearer invalid"}, 401),
                                 ({"MCP-Protocol-Version": "bad"}, 400)]:
                assert (await post("tools/list", {}, 4, **change)).status_code == code
            assert (await post("tools/list", {"x": "x"*9000}, 5)).status_code == 413
            listener.remaining = 0
            assert (await post("tools/list", {}, 6)).status_code == 429
            listener.revoke()
            assert (await post("tools/list", {}, 7)).status_code == 401
    asyncio.run(exercise())
