"""Persist the last live instruction version delivered to each scoped agent."""

from alembic import op
from harness.db import deliveries

revision = "0004"
down_revision = "0003"


def upgrade():
    deliveries.create(op.get_bind())


def downgrade():
    deliveries.drop(op.get_bind())
