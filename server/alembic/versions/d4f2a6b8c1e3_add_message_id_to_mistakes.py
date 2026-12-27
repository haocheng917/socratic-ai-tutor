"""add message_id to mistakes

Revision ID: d4f2a6b8c1e3
Revises: 5c1a9f2e7b30
Create Date: 2026-12-27 01:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4f2a6b8c1e3'
down_revision: Union[str, Sequence[str], None] = '5c1a9f2e7b30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 历史错误记录没有关联消息，先允许为空；新写入的错误都会带上 message_id
    op.add_column('mistakes', sa.Column('message_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'mistakes_message_id_fkey',
        'mistakes',
        'messages',
        ['message_id'],
        ['id'],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('mistakes_message_id_fkey', 'mistakes', type_='foreignkey')
    op.drop_column('mistakes', 'message_id')
