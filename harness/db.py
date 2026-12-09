import os
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import (
    Boolean,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    select,
)
from sqlalchemy.pool import StaticPool

meta = MetaData()


def table(name, *fields):
    return Table(name, meta, Column("id", String, primary_key=True), *fields)


def col(name, kind=String, **options):
    return Column(name, kind, nullable=False, **options)


patients = table("patients", col("day", Integer))
grants = table(
    "grants",
    col("patient"),
    col("role"),
    col("enabled", Boolean),
    col("version", Integer),
)
events = table(
    "assertions",
    col("patient", index=True),
    col("kind"),
    col("category"),
    col("actor"),
    col("effective", Integer),
    col("recorded", Integer),
    col("body", Text),
    col("target"),
    col("guard"),
    col("visibility"),
    col("fingerprint"),
    col("blocking", Boolean),
    col("expires", Integer),
)
tasks = table(
    "tasks",
    col("patient"),
    col("trigger_id"),
    col("due", Integer),
    col("state"),
    col("reason"),
    col("attempts", Integer),
    col("lease", Integer),
)
conflicts = table(
    "conflicts", col("patient"), col("reported"), col("current"), col("state")
)
outbox = table("outbox", col("patient"), col("trigger_id"), col("day", Integer))
audit = table(
    "audit",
    col("patient", index=True),
    col("actor"),
    col("purpose"),
    col("operation"),
    col("reason"),
    col("refs", Text),
    col("day", Integer),
    col("policy"),
    col("at"),
)
qualifiers = table(
    "qualifiers",
    col("patient"),
    col("instruction"),
    col("evidence"),
    col("relation"),
    col("until_day", Integer),
)


deliveries = table(
    "agent_deliveries",
    col("patient"),
    col("role"),
    col("lineage"),
    col("instruction"),
    col("decision"),
    col("day", Integer),
)


def database(url=None):
    url = url or os.getenv("DATABASE_URL", "sqlite:///.runtime/harness.sqlite")
    if url == "sqlite:///.runtime/harness.sqlite":
        Path(".runtime").mkdir(exist_ok=True)
    opts = {}
    if url.startswith("sqlite"):
        opts["connect_args"] = {"check_same_thread": False, "timeout": 30}
        if url == "sqlite://":
            opts["poolclass"] = StaticPool
    return create_engine(url, **opts)


@contextmanager
def transaction(engine, patient):
    with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        else:
            # Serialize all state transitions, including first-time creation, per patient.
            from sqlalchemy import text

            conn.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:patient))"),
                {"patient": patient},
            )
        yield conn


def rows(conn, tab, **filters):
    return list(conn.execute(select(tab).filter_by(**filters)).mappings())
