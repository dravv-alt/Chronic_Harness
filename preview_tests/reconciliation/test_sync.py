from contextlib import closing
import pytest
from chronic_preview.csv_import import candidates
from chronic_preview.contracts import DEMO
from chronic_preview.vault import Vault
from chronic_preview.reconciliation import Sync, steps
from ..vault.test_vault import owner
from ..ingestion.test_review import csv


def test_sync():
    with closing(DEMO.gateway()) as gw:
        vault = Vault(gw, owner)
        sync = Sync(vault)
        a, = candidates(csv, consent=True)
        b, = candidates(csv.replace(b"w1", b"w2"), consent=True)
        invalid, = candidates(csv.replace(b"w1,1", b"w3,2"), consent=True)
        def apply(n,*items):
            return sync.apply("csv", n, items, [i.review_id for i in items])
        with pytest.raises(ValueError):
            apply(1,a,invalid)
        assert not sync.cursor("csv") and not vault.measurements()
        assert apply(1,a,b) == "ACK" and apply(1,a,b) == "REPLAY"
        with pytest.raises(ValueError):
            apply(1,b)
        with pytest.raises(ValueError):
            apply(3,b)
        events = vault.measurements()
        assert steps(events) == (None,"AMBIGUOUS_OVERLAP")
        assert steps(events, confirmed_groups={e.event_id:"one" for e in events}) == (5000,"DOCUMENTED")
        assert sync.withdraw("csv","w1") == 1
        assert sync.withdraw("csv","w1") == 0
        assert steps(vault.measurements()) == (5000,"DOCUMENTED")
        with pytest.raises(PermissionError):
            apply(2,a)
        assert sync.cursor("csv")[0] == 1


def test_zero_vs_missing():
    with closing(DEMO.gateway()) as gw:
        vault = Vault(gw, owner)
        assert steps(vault.measurements()) == (None,"UNKNOWN")
        a, = candidates(csv.replace(b"5000",b"0"), consent=True)
        assert Sync(vault).apply("csv",1,[a],[a.review_id]) == "ACK"
        assert steps(vault.measurements()) == (0,"DOCUMENTED")
