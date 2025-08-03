"""Add info severity to issueseverity enum

Revision ID: 002_add_info_severity
Revises: 001_initial
Create Date: 2025-08-04 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '002_add_info_severity'
down_revision: Union[str, None] = '001_initial'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add the 'info' value to the existing issueseverity enum
    op.execute("ALTER TYPE issueseverity ADD VALUE IF NOT EXISTS 'info'")


def downgrade() -> None:
    # Note: PostgreSQL doesn't support removing enum values directly
    # This would require recreating the enum and updating all references
    pass
