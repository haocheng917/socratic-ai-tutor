"""drop knowledge gaps and convert message event to jsonb

Revision ID: 7900b0e80257
Revises: e6c4b1d2a9f0
Create Date: 2026-12-29 09:30:04.967153

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '7900b0e80257'
down_revision: Union[str, Sequence[str], None] = 'e6c4b1d2a9f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # knowledge_gap 功能已删除，清理遗留表
    if inspector.has_table('knowledge_gap_occurrences'):
        op.drop_table('knowledge_gap_occurrences')
    if inspector.has_table('knowledge_gaps'):
        op.drop_table('knowledge_gaps')

    # messages.event 从 varchar 改为 jsonb。历史数据里既有 JSON 文本，
    # 也有普通文本；普通文本转成 JSON 字符串保留，空字符串转为 NULL。
    op.execute('DROP FUNCTION IF EXISTS _migrate_message_event_to_jsonb(text)')
    op.execute(
        """
        CREATE FUNCTION _migrate_message_event_to_jsonb(value text)
        RETURNS jsonb
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF value IS NULL OR btrim(value) = '' THEN
                RETURN NULL;
            END IF;
            RETURN value::jsonb;
        EXCEPTION WHEN others THEN
            RETURN to_jsonb(value);
        END;
        $$
        """
    )
    op.alter_column('messages', 'event',
               existing_type=sa.VARCHAR(),
               type_=postgresql.JSONB(astext_type=sa.Text()),
               existing_nullable=True,
               postgresql_using='_migrate_message_event_to_jsonb(event)')
    op.execute('DROP FUNCTION IF EXISTS _migrate_message_event_to_jsonb(text)')

    op.alter_column('usages', 'type',
               existing_type=sa.VARCHAR(),
               nullable=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('usages', 'type',
               existing_type=sa.VARCHAR(),
               nullable=False)
    op.alter_column('messages', 'event',
               existing_type=postgresql.JSONB(astext_type=sa.Text()),
               type_=sa.VARCHAR(),
               existing_nullable=True,
               postgresql_using='event::text')
    op.create_table('knowledge_gaps',
    sa.Column('id', sa.INTEGER(), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.INTEGER(), autoincrement=False, nullable=False),
    sa.Column('subject', sa.VARCHAR(), autoincrement=False, nullable=False),
    sa.Column('description', sa.VARCHAR(), autoincrement=False, nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('knowledge_gaps_user_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('knowledge_gaps_pkey'))
    )
    op.create_index(op.f('ix_knowledge_gaps_user_id'), 'knowledge_gaps', ['user_id'], unique=False)
    op.create_table('knowledge_gap_occurrences',
    sa.Column('id', sa.INTEGER(), autoincrement=True, nullable=False),
    sa.Column('knowledge_gap_id', sa.INTEGER(), autoincrement=False, nullable=False),
    sa.Column('conversation_id', sa.INTEGER(), autoincrement=False, nullable=False),
    sa.Column('message_id', sa.INTEGER(), autoincrement=False, nullable=False),
    sa.ForeignKeyConstraint(['conversation_id'], ['tutor_conversations.id'], name=op.f('knowledge_gap_occurrences_conversation_id_fkey')),
    sa.ForeignKeyConstraint(['knowledge_gap_id'], ['knowledge_gaps.id'], name=op.f('knowledge_gap_occurrences_knowledge_gap_id_fkey')),
    sa.ForeignKeyConstraint(['message_id'], ['messages.id'], name=op.f('knowledge_gap_occurrences_message_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('knowledge_gap_occurrences_pkey'))
    )
