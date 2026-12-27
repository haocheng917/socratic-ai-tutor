"""add analysis tutor mode enum value

Revision ID: f2a7c9e1b3d4
Revises: d4f2a6b8c1e3
Create Date: 2026-12-27 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'f2a7c9e1b3d4'
down_revision: Union[str, Sequence[str], None] = 'd4f2a6b8c1e3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """补充作业/试卷分析教学方式对应的枚举值。"""
    op.execute("ALTER TYPE tutormode ADD VALUE IF NOT EXISTS 'ANALYSIS'")


def downgrade() -> None:
    # PostgreSQL 不支持直接删除枚举值，回退需要重建 tutormode 类型。
    pass
