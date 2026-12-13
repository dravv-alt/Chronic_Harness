"""Interactive local review of a synthetic native test export."""
import json
from contextlib import closing
from ..contracts import DEMO, Session
from ..devices import Connection
from ..vault import Vault


def review(raw, platform, origin, metric, confirm, display):
    """Ephemeral session. No file paths or device commands accepted from MCP."""
    with closing(DEMO.gateway()) as gateway:
        vault = Vault(gateway, lambda: Session("owner","patient",
                                              frozenset({"read","approve","propose"})))
        source = Connection(vault,platform,origin,{metric})
        source.channel.rotate()
        packet = source.channel.seal(raw,1)
        items = source.review(packet,1)
        for item in items:
            event = item.event
            display(json.dumps(dict(source=origin, metric=metric, value=event.original,
                unit=event.original_unit, start=event.effective.isoformat(),
                end=event.end.isoformat() if event.end else None,
                recorded=event.recorded_at.isoformat(), review=item.review_id)))
        if confirm("Approve these synthetic measurements for this session? Type APPROVE ") != "APPROVE":
            return {"state":"DECLINED"}
        source.apply(packet,1,[i.review_id for i in items])
        return source.status()
