"""create_position_and_compensation_planning_tables

Revision ID: 4f910a552b81
Revises: 3eb33c1407da
Create Date: 2026-07-21 14:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '4f910a552b81'
down_revision: Union[str, Sequence[str], None] = '3eb33c1407da'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. hr_positions
    op.create_table(
        'hr_positions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('organization_id', sa.UUID(), nullable=True),
        sa.Column('legal_entity_id', sa.UUID(), nullable=True),
        sa.Column('title', sa.String(length=100), nullable=False),
        sa.Column('department_id', sa.UUID(), nullable=False),
        sa.Column('job_grade_id', sa.UUID(), nullable=True),
        sa.Column('reports_to_position_id', sa.UUID(), nullable=True),
        sa.Column('cost_center', sa.String(length=50), nullable=False),
        sa.Column('budgeted_headcount', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='Open'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.UUID(), nullable=True),
        sa.Column('updated_by', sa.UUID(), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false'),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['job_grade_id'], ['hr_job_grades.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['legal_entity_id'], ['hr_legal_entities.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['reports_to_position_id'], ['hr_positions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_hr_positions_org', 'hr_positions', ['organization_id', 'is_deleted'])
    op.create_index('idx_hr_position_dept_status', 'hr_positions', ['organization_id', 'department_id', 'status'])

    # 2. hr_position_assignments
    op.create_table(
        'hr_position_assignments',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('organization_id', sa.UUID(), nullable=True),
        sa.Column('position_id', sa.UUID(), nullable=False),
        sa.Column('employee_id', sa.UUID(), nullable=False),
        sa.Column('assigned_from', sa.Date(), nullable=False),
        sa.Column('assigned_to', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.UUID(), nullable=True),
        sa.Column('updated_by', sa.UUID(), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false'),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['position_id'], ['hr_positions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_hr_pos_assignment_active', 'hr_position_assignments', ['organization_id', 'position_id', 'assigned_to'])

    # 3. Add position_id FK to hr_job_requisitions
    op.add_column('hr_job_requisitions', sa.Column('position_id', sa.UUID(), nullable=True))
    op.create_foreign_key('fk_hr_job_requisitions_position_id', 'hr_job_requisitions', 'hr_positions', ['position_id'], ['id'], ondelete='SET NULL')

    # 4. hr_comp_cycles
    op.create_table(
        'hr_comp_cycles',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('organization_id', sa.UUID(), nullable=True),
        sa.Column('cycle_name', sa.String(length=100), nullable=False),
        sa.Column('period', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='Planning'),
        sa.Column('effective_date', sa.Date(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.UUID(), nullable=True),
        sa.Column('updated_by', sa.UUID(), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_hr_comp_cycles_org', 'hr_comp_cycles', ['organization_id', 'is_deleted'])

    # 5. hr_comp_budget_pools
    op.create_table(
        'hr_comp_budget_pools',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('organization_id', sa.UUID(), nullable=True),
        sa.Column('comp_cycle_id', sa.UUID(), nullable=False),
        sa.Column('scope_type', sa.String(length=20), nullable=False),
        sa.Column('scope_reference_id', sa.UUID(), nullable=True),
        sa.Column('total_budget_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False, server_default='USD'),
        sa.Column('allocated_amount', sa.Numeric(precision=12, scale=2), nullable=False, server_default='0.00'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.UUID(), nullable=True),
        sa.Column('updated_by', sa.UUID(), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false'),
        sa.ForeignKeyConstraint(['comp_cycle_id'], ['hr_comp_cycles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_hr_comp_pool_cycle_scope', 'hr_comp_budget_pools', ['organization_id', 'comp_cycle_id', 'scope_type'])

    # 6. hr_merit_recommendations
    op.create_table(
        'hr_merit_recommendations',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('organization_id', sa.UUID(), nullable=True),
        sa.Column('comp_cycle_id', sa.UUID(), nullable=False),
        sa.Column('budget_pool_id', sa.UUID(), nullable=False),
        sa.Column('employee_id', sa.UUID(), nullable=False),
        sa.Column('position_id', sa.UUID(), nullable=True),
        sa.Column('manager_id', sa.UUID(), nullable=False),
        sa.Column('recommended_increase_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('recommended_increase_percentage', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('linked_performance_rating', sa.Numeric(precision=3, scale=2), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='Draft'),
        sa.Column('justification', sa.Text(), nullable=True),
        sa.Column('compensation_revision_id', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.UUID(), nullable=True),
        sa.Column('updated_by', sa.UUID(), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false'),
        sa.ForeignKeyConstraint(['budget_pool_id'], ['hr_comp_budget_pools.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['comp_cycle_id'], ['hr_comp_cycles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['compensation_revision_id'], ['hr_compensation_revisions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['manager_id'], ['employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['position_id'], ['hr_positions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_hr_merit_rec_cycle_emp', 'hr_merit_recommendations', ['organization_id', 'comp_cycle_id', 'employee_id'])


def downgrade() -> None:
    op.drop_table('hr_merit_recommendations')
    op.drop_table('hr_comp_budget_pools')
    op.drop_table('hr_comp_cycles')
    op.drop_constraint('fk_hr_job_requisitions_position_id', 'hr_job_requisitions', type_='foreignkey')
    op.drop_column('hr_job_requisitions', 'position_id')
    op.drop_table('hr_position_assignments')
    op.drop_table('hr_positions')
