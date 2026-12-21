"""add message reasoning/tool fields and rename mistakes.student

Revision ID: 23f6a73c7ae5
Revises: c08ce6dff45f
Create Date: 2026-12-21 08:15:06.579136

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '23f6a73c7ae5'
down_revision: Union[str, Sequence[str], None] = 'c08ce6dff45f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('messages', sa.Column('reasoning_content', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('messages', sa.Column('tool_calls', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('messages', sa.Column('tool_call_id', sa.String(), nullable=True))
    # 仅改列名，保留原有外键和数据，避免 ADD NOT NULL + DROP 造成数据丢失
    op.alter_column('mistakes', 'student', new_column_name='student_id')


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('mistakes', 'student_id', new_column_name='student')
    op.drop_column('messages', 'tool_call_id')
    op.drop_column('messages', 'tool_calls')
    op.drop_column('messages', 'reasoning_content')
