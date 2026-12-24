"""Create the application schema baseline.

Revision ID: 20260711_01
Revises:
"""
from alembic import op

from app.database import Base
from app import models  # noqa: F401

revision = "20260711_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # create_all is intentional for the first cross-database baseline. Existing
    # SQLite installations are stamped after their legacy column upgrades.
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
