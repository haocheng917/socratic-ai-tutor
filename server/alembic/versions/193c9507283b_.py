"""add message event and conversation student_id

Revision ID: 193c9507283b
Revises: b7c8d9e0f1a2
Create Date: 2026-12-26 12:00:59.696847

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '193c9507283b'
down_revision: Union[str, Sequence[str], None] = 'b7c8d9e0f1a2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('messages', sa.Column('event', sa.String(), nullable=True))

    # 旧会话没有学生归属，按需求直接清空会话相关数据后再加非空列。
    # 注意：该操作不可逆，downgrade 不会恢复这些数据。
    op.execute('TRUNCATE TABLE tutor_conversations CASCADE')

    op.add_column(
        'tutor_conversations',
        sa.Column('student_id', sa.Integer(), nullable=False),
    )
    op.create_foreign_key(
        'fk_tutor_conversations_student_id_students',
        'tutor_conversations',
        'students',
        ['student_id'],
        ['id'],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        'fk_tutor_conversations_student_id_students',
        'tutor_conversations',
        type_='foreignkey',
    )
    op.drop_column('tutor_conversations', 'student_id')
    op.drop_column('messages', 'event')
