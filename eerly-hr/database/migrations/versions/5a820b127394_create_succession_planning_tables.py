"""create succession planning tables

Revision ID: 5a820b127394
Revises: 4f910a552b81
Create Date: 2026-07-21 11:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '5a820b127394'
down_revision: Union[str, None] = '4f910a552b81'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add is_critical to hr_positions
    op.add_column('hr_positions', sa.Column('is_critical', sa.Boolean(), server_default='false', nullable=False))

    # 2. Create hr_succession_pools
    op.create_table(
        'hr_succession_pools',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE', use_alter=True, name='fk_org_id'), nullable=True, index=True),
        sa.Column('position_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('hr_positions.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('last_reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false', index=True),
        sa.UniqueConstraint('organization_id', 'position_id', name='uq_succession_pool_org_pos')
    )

    # 3. Create hr_successor_candidates
    op.create_table(
        'hr_successor_candidates',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE', use_alter=True, name='fk_org_id'), nullable=True, index=True),
        sa.Column('pool_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('hr_succession_pools.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('employee_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('readiness_rating', sa.String(length=50), nullable=False),
        sa.Column('potential_rating', sa.String(length=50), nullable=False),
        sa.Column('rationale_notes', sa.Text(), nullable=True),
        sa.Column('development_plan_type', sa.String(length=50), nullable=True),
        sa.Column('development_plan_reference_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false', index=True),
        sa.UniqueConstraint('pool_id', 'employee_id', name='uq_successor_candidate_pool_emp')
    )

    # 4. Create hr_succession_reviews
    op.create_table(
        'hr_succession_reviews',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE', use_alter=True, name='fk_org_id'), nullable=True, index=True),
        sa.Column('pool_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('hr_succession_pools.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('reviewed_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('employees.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('changes_summary', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false', index=True)
    )


def downgrade() -> None:
    op.drop_table('hr_succession_reviews')
    op.drop_table('hr_successor_candidates')
    op.drop_table('hr_succession_pools')
    op.drop_column('hr_positions', 'is_critical')
