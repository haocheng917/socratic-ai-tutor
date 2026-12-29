"""add credits and credit transactions

Revision ID: e6c4b1d2a9f0
Revises: f2a7c9e1b3d4
Create Date: 2026-12-27 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e6c4b1d2a9f0'
down_revision: Union[str, Sequence[str], None] = 'f2a7c9e1b3d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 新用户默认赠送的积分
    user_columns = {column['name'] for column in inspector.get_columns('users')}
    if 'credits' not in user_columns:
        op.add_column(
            'users',
            sa.Column('credits', sa.Integer(), nullable=False, server_default='1000'),
        )
    for column in ('lifetime_conversations', 'daily_conversations'):
        if column in user_columns:
            op.drop_column('users', column)

    # 订单同时支持会员套餐与积分套餐，plan_code / credits 二选一
    order_columns = {column['name'] for column in inspector.get_columns('orders')}
    if 'credits' not in order_columns:
        op.add_column('orders', sa.Column('credits', sa.Integer(), nullable=True))
    op.alter_column(
        'orders',
        'plan_code',
        existing_type=sa.String(),
        nullable=True,
    )
    if 'duration_days' in order_columns:
        op.drop_column('orders', 'duration_days')

    credit_type = sa.Enum(
        'REGISTER',
        'PURCHASE',
        'CONSUME',
        'MEMBERSHIP_REWARD',
        'MEMBERSHIP_UPGRADE',
        name='credittransactiontype',
    )
    credit_type.create(bind, checkfirst=True)

    # 开发环境 create_all 可能已经建过该表，避免重复建表
    if not sa.inspect(bind).has_table('credit_transactions'):
        op.create_table(
            'credit_transactions',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('amount', sa.Integer(), nullable=False),
            sa.Column('type', credit_type, nullable=False),
            sa.Column('description', sa.String(length=255), nullable=True),
            sa.Column(
                'conversation_id',
                sa.Integer(),
                sa.ForeignKey('tutor_conversations.id'),
                nullable=True,
            ),
            sa.Column(
                'created_at',
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('credit_transactions')
    sa.Enum(name='credittransactiontype').drop(op.get_bind(), checkfirst=True)

    op.add_column(
        'orders',
        sa.Column('duration_days', sa.Integer(), nullable=False, server_default='30'),
    )
    op.alter_column(
        'orders',
        'plan_code',
        existing_type=sa.String(),
        nullable=False,
    )
    op.drop_column('orders', 'credits')

    op.add_column(
        'users',
        sa.Column('lifetime_conversations', sa.Integer(), nullable=False, server_default='0'),
    )
    op.add_column(
        'users',
        sa.Column('daily_conversations', sa.Integer(), nullable=False, server_default='0'),
    )
    op.drop_column('users', 'credits')
