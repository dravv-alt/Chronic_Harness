"""Additional governing evidence and time-bound documented exceptions."""

from alembic import op
from harness.db import qualifiers

revision = "0002"
down_revision = "0001"


def upgrade():
    qualifiers.create(op.get_bind())


def downgrade():
    qualifiers.drop(op.get_bind())
