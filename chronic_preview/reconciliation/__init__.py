"""Atomic source checkpoints and conservative interval reconciliation."""
from datetime import datetime, timezone
from ..contracts import DEMO
from ..gateway import utc
from ..ingestion import commit_review
from ..run_store import digest
from ..vault import identity


class Sync:
    def __init__(self, vault):
        self.vault = vault
        with vault.store.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS import_cursor(
                origin TEXT PRIMARY KEY, sequence INTEGER, fingerprint TEXT, synced TEXT)""")
            db.execute("CREATE TABLE IF NOT EXISTS withdrawn(source TEXT PRIMARY KEY)")

    def cursor(self, origin):
        self.vault.require("read")
        return self.vault.store.conn.execute(
            "SELECT sequence,fingerprint,synced FROM import_cursor WHERE origin=?",
            (digest(origin),)).fetchone()

    def apply(self, origin, sequence, candidates, approvals):
        self.vault.require("approve")
        if (type(sequence) is not int or sequence < 1 or not 1 <= len(candidates) <= 500
                or len(candidates) != len(approvals)):
            raise ValueError("invalid batch")
        for item, approval in zip(candidates, approvals):
            if item.event.source.origin != origin or approval != item.review_id:
                raise PermissionError("unapproved or mixed source")
        fingerprint = digest("".join(approvals))
        with self.vault.store.transaction() as db:
            last = self.cursor(origin)
            for item in candidates:
                if db.execute("SELECT 1 FROM withdrawn WHERE source=?",
                              (identity(item.event),)).fetchone():
                    raise PermissionError("withdrawn source")
            if last and sequence == last[0] and fingerprint == last[1]:
                return "REPLAY"
            if sequence != (last[0]+1 if last else 1):
                raise ValueError("backfill required")
            for item, approval in zip(candidates, approvals):
                commit_review(self.vault, item, approval)
            db.execute("INSERT OR REPLACE INTO import_cursor VALUES(?,?,?,?)",
                       (digest(origin), sequence, fingerprint,
                        utc(datetime.now(timezone.utc).replace(microsecond=0))))
        return "ACK"

    def withdraw(self, origin, record):
        """Fence first, then erase each revision using the gateway's own transactions."""
        self.vault.require("delete")
        key = digest(origin+"/"+record)
        with self.vault.store.transaction() as db:
            db.execute("INSERT OR IGNORE INTO withdrawn VALUES(?)", (key,))
            ids = db.execute("SELECT csu_id FROM csu WHERE slot=? AND state!='tombstoned'",
                             ("metric:"+key,)).fetchall()
        for row in ids:
            self.vault.require("delete")
            self.vault.gateway.request_delete(agent="fixture-owner", role_name="clinician",
                purpose="deletion", patient_id=DEMO.subject, target_csu_id=row[0],
                reason="synthetic source deletion",
                tx_now=utc(datetime.now(timezone.utc).replace(microsecond=0)))
        return len(ids)


def steps(events, *, confirmed_groups=None):
    """Only a trusted review may establish cross-provider equivalence."""
    unique, groups = {}, {}
    for event in events:
        if event.event_type != "steps":
            continue
        if not event.end or event.verification != "reviewed":
            return None, "REVIEW_REQUIRED"
        group = (confirmed_groups or {}).get(event.event_id, event.event_id)
        signature = event.effective, event.end, event.components
        if group in groups and groups[group] != signature:
            return None, "CONFLICT"
        groups[group] = signature
        unique[group] = event
    ordered = sorted(unique.values(), key=lambda e:e.effective)
    if not ordered:
        return None, "UNKNOWN"
    if any(a.end > b.effective for a,b in zip(ordered,ordered[1:])):
        return None, "AMBIGUOUS_OVERLAP"
    return sum(int(e.components[0]) for e in ordered), "DOCUMENTED"
