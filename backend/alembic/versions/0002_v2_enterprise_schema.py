"""ReportGenie v2.0 Enterprise schema migration (23 new tables).

Revision ID: 0002_v2_enterprise_schema
Revises: 0001_initial_schema
Create Date: 2026-12-23
"""

from alembic import op
from app.db.base import Base
import app.models  # noqa: F401

revision = "0002_v2_enterprise_schema"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    # Retain v1.0 tables on targeted v2.0 rollback
    from app.models import v2_enterprise

    bind = op.get_bind()
    tables = [
        t for name, t in Base.metadata.tables.items()
        if any(getattr(cls, "__tablename__", None) == name for cls in v2_enterprise.__dict__.values())
    ]
    for tbl in reversed(tables):
        tbl.drop(bind=bind, checkfirst=True)
