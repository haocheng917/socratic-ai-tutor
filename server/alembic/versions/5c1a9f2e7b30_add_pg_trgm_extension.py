"""add pg_trgm extension for knowledge point similarity search

Revision ID: 5c1a9f2e7b30
Revises: 50bcc1a27a5f
Create Date: 2026-12-26 22:10:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '5c1a9f2e7b30'
down_revision: Union[str, Sequence[str], None] = '50bcc1a27a5f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # KnowledgePointRepository.search_knowledge_points uses similarity(),
    # which is provided by the pg_trgm extension.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
