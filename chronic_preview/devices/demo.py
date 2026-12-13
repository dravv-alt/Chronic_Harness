"""Entirely authored samples, no phone or patient records."""
import json
from ..contracts import Session
from ..vault import Vault
from . import Connection

SOURCES = {"samsung": ("android","synthetic.samsung"),
           "google": ("android","synthetic.google"),
           "apple": ("ios","synthetic.apple")}


def example(platform, origin):
    return json.dumps([dict(platform=platform,origin=origin,id="steps1",metric="steps",
        start="2025-01-01T08:00:00Z",end="2025-01-01T09:00:00Z",
        recorded="2025-01-02T00:00:00Z",value="5000",unit="1")]).encode()


def connected(gateway, name):
    platform, origin = SOURCES[name]
    vault = Vault(gateway, lambda: Session("owner","patient",frozenset({"read","approve","propose"})))
    source = Connection(vault, platform, origin, {"steps"})
    source.channel.rotate()
    packet = source.channel.seal(example(platform,origin), 1)
    items = source.review(packet, 1)
    # Fixture-only scripted approval. Never accept external input on this path.
    source.apply(packet, 1, [i.review_id for i in items])
    return source
