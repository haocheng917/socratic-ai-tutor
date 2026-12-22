"""add new tutor mode enum values

Revision ID: b7c8d9e0f1a2
Revises: 0a71f1cf7857
Create Date: 2026-12-21 23:22:00.000000

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'b7c8d9e0f1a2'
down_revision: Union[str, Sequence[str], None] = '0a71f1cf7857'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """补充 TutorMode 中新增的教学方式枚举值。"""
    for value in ('LEARNING', 'TRAINING', 'CORRECTION'):
        op.execute(f"ALTER TYPE tutormode ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    # PostgreSQL 不支持直接删除枚举值，回退需要重建 tutormode 类型。
    pass
