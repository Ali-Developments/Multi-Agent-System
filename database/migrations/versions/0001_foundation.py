"""Initial relational foundation. Immutable schema snapshot in schema_v1."""
from alembic import op
from database.migrations.schema_v1 import metadata

revision = "0001"
down_revision = None


def upgrade():
    metadata.create_all(op.get_bind())


def downgrade():
    metadata.drop_all(op.get_bind())
