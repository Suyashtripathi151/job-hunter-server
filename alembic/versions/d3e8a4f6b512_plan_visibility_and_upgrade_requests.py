"""plan visibility and upgrade requests

Revision ID: d3e8a4f6b512
Revises: a7f3e9c1d284
Create Date: 2026-07-21 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'd3e8a4f6b512'
down_revision = 'a7f3e9c1d284'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'subscription_plans',
        sa.Column('visibility', sa.String(length=16), nullable=False, server_default='public'),
    )
    op.create_table('plan_upgrade_requests',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('requested_plan_id', sa.Integer(), nullable=False),
    sa.Column('note', sa.Text(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('reviewed_by', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['requested_plan_id'], ['subscription_plans.id'], ),
    sa.ForeignKeyConstraint(['reviewed_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_plan_upgrade_requests_user_id'), 'plan_upgrade_requests', ['user_id'], unique=False)
    op.create_index(op.f('ix_plan_upgrade_requests_status'), 'plan_upgrade_requests', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_plan_upgrade_requests_status'), table_name='plan_upgrade_requests')
    op.drop_index(op.f('ix_plan_upgrade_requests_user_id'), table_name='plan_upgrade_requests')
    op.drop_table('plan_upgrade_requests')
    op.drop_column('subscription_plans', 'visibility')
