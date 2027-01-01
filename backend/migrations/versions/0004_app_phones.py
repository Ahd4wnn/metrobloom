"""phones that get order updates in the app

Revision ID: 0004
Revises: 0003
Create Date: 2027-01-01 12:40:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0004'
down_revision: str | Sequence[str] | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('app_phones',
    sa.Column('token', sa.Text(), nullable=False),
    sa.Column('session_hash', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['session_hash'], ['sessions.token_hash'], name=op.f('fk_app_phones_session_hash'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('token', name=op.f('pk_app_phones'))
    )
    op.create_index(op.f('ix_app_phones_session_hash'), 'app_phones', ['session_hash'], unique=False)
    op.add_column('messages', sa.Column('app', sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.execute("DELETE FROM messages WHERE app")
    op.drop_column('messages', 'app')
    op.drop_index(op.f('ix_app_phones_session_hash'), table_name='app_phones')
    op.drop_table('app_phones')
