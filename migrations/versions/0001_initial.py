"""Initial local research schema."""

from alembic import op
from harness.db import meta

revision = "0001"
down_revision = None


def upgrade():
    meta.create_all(
        op.get_bind(),
        tables=[t for t in meta.sorted_tables if t.name in INITIAL_TABLES],
    )


def downgrade():
    meta.drop_all(
        op.get_bind(),
        tables=[t for t in meta.sorted_tables if t.name in INITIAL_TABLES],
    )


INITIAL_TABLES = {
    "patients",
    "grants",
    "assertions",
    "tasks",
    "conflicts",
    "outbox",
    "audit",
}
