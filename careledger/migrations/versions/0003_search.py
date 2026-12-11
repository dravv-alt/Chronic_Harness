"""Index temporal lookups and role-governed PostgreSQL full-text candidates."""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_index(
        "ix_patient_temporal", "assertions", ["patient", "effective", "recorded"]
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX ix_visible_text ON assertions USING gin(to_tsvector('simple',body)) WHERE visibility='available'"
        )


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.drop_index("ix_visible_text", table_name="assertions")
    op.drop_index("ix_patient_temporal", table_name="assertions")
