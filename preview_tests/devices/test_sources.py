from contextlib import closing
import json
import pytest

from chronic_preview.contracts import DEMO
from chronic_preview.devices.demo import connected, example, SOURCES
from chronic_preview.devices import Connection, METRICS
from chronic_preview.vault import Vault
from chronic_preview.registry import Dispatcher
from chronic_preview.demo import demo_reader, demo_request
from ..vault.test_vault import owner


@pytest.mark.parametrize("name", SOURCES)
def test_provider(name):
    r = demo_reader()
    with closing(r.gateway):
        source = connected(r.gateway, name)
        assert source.status()["coverage"] == ["steps"]
        assert not source.sync.vault.measurements()
        d = Dispatcher(r,demo_request(),connection=source)
        args = dict(schema_version="1",idempotency_key="trial")
        tool = "device_read_measurements"
        assert d.call(tool,args).measurements[0].value == "5000"
        source.grants = frozenset()
        assert not source.status()["last_sync"] and tool not in d.discover()
        assert d.call(tool,args).status == "RESTRICTED"
        source.grants = {"steps"}
        assert source.measurements()
        source.channel.revoke()
        assert d.call(tool,args).status == "RESTRICTED"


@pytest.mark.parametrize("platform", ["android","ios"])
def test_packet(platform):
    with closing(DEMO.gateway()) as gw:
        src = Connection(Vault(gw, owner),platform,"source.example",METRICS)
        src.channel.rotate()
        base = json.loads(example(platform,src.origin))[0]
        rows = [base]
        for metric,unit,value in [("pulse","/min","77"),("weight","kg","70.3"),
                                  ("nutrition","kcal","240"),("sleep","min","52")]:
            rows.append(dict(base,id=metric,metric=metric,value=value,unit=unit))
        packet = src.channel.seal(json.dumps(rows).encode(),1)
        assert b"source.example" not in packet
        ids = [item.review_id for item in src.review(packet,1)]
        with pytest.raises(ValueError):
            src.apply(packet,1,ids[:-1])
        assert not src.measurements()
        assert src.apply(packet,1,ids) == "ACK"
        assert src.apply(packet,1,ids) == "REPLAY"
        assert set(src.status()["coverage"]) == METRICS
        with pytest.raises(PermissionError):
            src.review(packet[:-1]+bytes([packet[-1]^1]),1)
        with pytest.raises(PermissionError):
            src.review(packet,2)
        src.channel.rotate()
        with pytest.raises(PermissionError):
            src.review(packet,1)
        for change in [dict(origin="wrong"),dict(recorded="2099-01-01T00:00:00Z"),
                       dict(metric="medication"),dict(start="2025-01-01T08:00:00")]:
            raw = json.dumps([dict(base,**change)]).encode()
            with pytest.raises((PermissionError,ValueError)):
                src.review(src.channel.seal(raw,2),2)


def test_missing_data_unknown():
    with closing(DEMO.gateway()) as gw:
        src = Connection(Vault(gw,owner),"ios","apple.example",{"steps"})
        src.channel.rotate()
        assert src.status()["state"] == "UNKNOWN"
        with pytest.raises(ValueError):
            src.review(src.channel.seal(b"[]",1),1)
