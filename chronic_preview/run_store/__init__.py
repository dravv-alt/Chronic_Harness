"""Per-attempt run journal. Existing Day 1 rows remain readable."""
from dataclasses import dataclass
from hashlib import sha256
import json


def digest(text):
    return sha256(text.encode()).hexdigest()


class Superseded(Exception):
    pass


@dataclass
class Journal:
    db: object
    key: str
    attempt: int

    @classmethod
    def begin(cls, db, req, budget):
        key = digest("v1/owner/" + req.request_id)
        fingerprint = digest(req.model_dump_json() + "/" + str(budget))
        db.execute("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, hash TEXT, state TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS transitions(id TEXT, state TEXT)")
        db.execute("""CREATE TABLE IF NOT EXISTS attempts(
            id TEXT, attempt INTEGER, version TEXT, budget INTEGER, step TEXT,
            error TEXT, refs TEXT, PRIMARY KEY(id,attempt))""")
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO runs VALUES(?,?,'RECEIVED')", (key, fingerprint))
            prior, state = db.execute("SELECT hash,state FROM runs WHERE id=?", (key,)).fetchone()
            if prior != fingerprint:
                raise ValueError("CHANGED_PAYLOAD")
            if state == "CANCELLED":
                return None
            attempt = db.execute("SELECT COALESCE(MAX(attempt),0)+1 FROM attempts WHERE id=?",
                                 (key,)).fetchone()[0]
            db.execute("INSERT INTO attempts VALUES(?,?,'1',?,'RECEIVED',NULL,NULL)",
                       (key, attempt, budget))
            journal = cls(db, key, attempt)
            journal._write("RECEIVED")
            return journal

    def _write(self, state, error=None, refs=()):
        changed = self.db.execute("""UPDATE runs SET state=? WHERE id=? AND state!='CANCELLED'
            AND ?=(SELECT MAX(attempt) FROM attempts WHERE id=?)""",
            (state, self.key, self.attempt, self.key))
        if not changed.rowcount:
            raise Superseded()
        self.db.execute("INSERT INTO transitions VALUES(?,?)", (self.key, state))
        self.db.execute("UPDATE attempts SET step=?,error=?,refs=? WHERE id=? AND attempt=?",
                        (state, error, json.dumps(sorted(digest(r) for r in refs)),
                         self.key, self.attempt))

    def mark(self, state, error=None, refs=()):
        with self.db:
            self._write(state, error, refs)
        return {"status": state, **({"error": error} if error else {})}

    def trace(self, task, outcome):
        with self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS worker_trace(
                run TEXT, attempt INTEGER, role TEXT, purpose TEXT, budget INTEGER,
                outcome TEXT, PRIMARY KEY(run,attempt,role))""")
            self.db.execute("INSERT INTO worker_trace VALUES(?,?,?,?,?,?)",
                            (self.key, self.attempt, task.role, task.purpose, task.budget, outcome))
