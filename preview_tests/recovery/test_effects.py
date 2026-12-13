from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import os
import sqlite3
import subprocess
import sys

import pytest

from chronic_preview.contracts import EffectProposal
from chronic_preview.outbox import Authority, Simulation, approval_for, Lease

now = datetime(2025, 1, 2, tzinfo=timezone.utc)


def proposed(**overrides):
    fields = dict(schema_version="1", action="simulate_reminder", plan_version="plan1",
                  basis=("obs1",), actor="owner", scope="synthetic", approval="0"*64,
                  due=now, expiry=now+timedelta(hours=1), idempotency_key="reminder1")
    p = EffectProposal(**(fields | overrides))
    return p.model_copy(update={"approval": approval_for(p)})


proposal = proposed()
approved = Authority("plan1", frozenset(["obs1"]), proposal.approval,
                     now, now+timedelta(hours=1), True)


def simulator(db):
    return Simulation(db, lambda: approved, lambda: now)


def count(db):
    return db.execute("SELECT count(*) FROM local_receipts").fetchone()[0]


@pytest.mark.parametrize("changed", [
    dict(plan="plan2"), dict(conflict=True), dict(enabled=False), dict(approval="wrong"),
    dict(basis=frozenset()), dict(valid_from=now+timedelta(days=1)), dict(valid_until=now)])
def test_stale(changed):
    with closing(sqlite3.connect(":memory:")) as db:
        sim = simulator(db)
        sim.enqueue(proposal)
        lease = sim.claim(proposal)
        sim.current = lambda: replace(approved, **changed)
        assert sim.dispatch(proposal, lease) == "CANCELLED"
        assert count(db) == 0


def test_reclaim_skew_and_timezones():
    with closing(sqlite3.connect(":memory:")) as db:
        sim = simulator(db)
        assert sim.enqueue(proposal) == sim.enqueue(proposal) == "PENDING"
        with pytest.raises(ValueError):
            sim.enqueue(proposed(plan_version="changed"))
        first = sim.claim(proposal)
        assert sim.claim(proposal) is None
        zone = timezone(timedelta(hours=5, minutes=30))
        sim.clock = lambda: (now+timedelta(seconds=21)).astimezone(zone)
        second = sim.claim(proposal)
        assert second.fence == 2
        assert sim.dispatch(proposal, first) == "FENCED"
        assert sim.dispatch(proposal, second) == "SIMULATED"
        assert sim.dispatch(proposal, second) == "FENCED"
        assert sim.claim(proposal) == "SIMULATED" and count(db) == 1


@pytest.mark.parametrize("seconds", [-1, 20, 3601])
def test_clock_jump(seconds):
    with closing(sqlite3.connect(":memory:")) as db:
        sim = simulator(db)
        sim.enqueue(proposal)
        lease = sim.claim(proposal)
        sim.clock = lambda: now + timedelta(seconds=seconds)
        assert sim.dispatch(proposal, lease) == "CANCELLED"
        assert count(db) == 0


def test_timeout_unknown():
    with closing(sqlite3.connect(":memory:")) as db:
        sim = simulator(db)
        sim.enqueue(proposal)
        def timeout():
            raise TimeoutError()
        sim.current = timeout
        with pytest.raises(TimeoutError):
            sim.dispatch(proposal, sim.claim(proposal))
        assert sim.claim(proposal) == sim.claim(proposal) == "UNKNOWN_EFFECT"
        assert count(db) == 0


@pytest.mark.parametrize("stage", ["before_commit", "after_commit", "before_effect", "after_effect"])
def test_process_exit(tmp_path, stage):
    path = tmp_path / "effects.sqlite"
    crash = subprocess.run([sys.executable, "-m", "preview_tests.recovery.test_effects",
                            str(path), stage], timeout=30)
    assert crash.returncode == 73
    with closing(sqlite3.connect(path)) as db:
        sim = simulator(db)
        if stage == "before_commit":
            assert db.execute("SELECT count(*) FROM intents").fetchone()[0] == 0
            assert db.execute("SELECT count(*) FROM effect_events").fetchone()[0] == 0
            return
        result = sim.claim(proposal)
        if stage == "after_commit":
            assert isinstance(result, Lease)
            assert sim.dispatch(proposal, result) == "SIMULATED"
        if stage == "before_effect":
            assert result == "UNKNOWN_EFFECT" and count(db) == 0
            return
        assert sim.claim(proposal) == "SIMULATED" and count(db) == 1


if __name__ == "__main__":
    db = sqlite3.connect(sys.argv[1])
    sim = simulator(db)
    def stop(stage):
        if stage == sys.argv[2]:
            os._exit(73)
    if sys.argv[2] == "before_commit":
        db.create_function("stop_now", 0, lambda: stop("before_commit"))
        db.execute("""CREATE TRIGGER trip AFTER INSERT ON effect_events
                      BEGIN SELECT stop_now(); END""")
    sim.enqueue(proposal)
    stop("after_commit")
    sim.dispatch(proposal, sim.claim(proposal), checkpoint=stop)
