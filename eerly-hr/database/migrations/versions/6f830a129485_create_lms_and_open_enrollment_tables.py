"""create lms and open enrollment tables

Revision ID: 6f830a129485
Revises: 5a820b127394
Create Date: 2026-07-21 11:24:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '6f830a129485'
down_revision: Union[str, None] = '5a820b127394'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add plan_year to hr_benefit_plans
    op.add_column('hr_benefit_plans', sa.Column('plan_year', sa.String(length=10), nullable=True))

    # 2. Add triggered_by to hr_benefit_enrollments
    op.add_column('hr_benefit_enrollments', sa.Column('triggered_by', sa.String(length=50), server_default='Open Enrollment', nullable=True))

    # 3. Create hr_benefit_life_events
    op.create_table(
        'hr_benefit_life_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE', use_alter=True, name='fk_org_id'), nullable=True, index=True),
        sa.Column('employee_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('event_type', sa.String(length=100), nullable=False),
        sa.Column('event_date', sa.Date(), nullable=False),
        sa.Column('reported_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('special_window_end', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=50), server_default='Approved', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false', index=True)
    )

    # 4. Create hr_courses
    op.create_table(
        'hr_courses',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE', use_alter=True, name='fk_org_id'), nullable=True, index=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.String(length=1000), nullable=True),
        sa.Column('category', sa.String(length=100), nullable=False),
        sa.Column('is_mandatory', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('duration', sa.String(length=50), nullable=False),
        sa.Column('delivery_mode', sa.String(length=50), server_default='E-Learning', nullable=False),
        sa.Column('content_reference', sa.String(length=500), nullable=True),
        sa.Column('skill_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('hr_skills.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false', index=True)
    )

    # 5. Create hr_course_enrollments
    op.create_table(
        'hr_course_enrollments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE', use_alter=True, name='fk_org_id'), nullable=True, index=True),
        sa.Column('employee_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('course_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('hr_courses.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('assigned_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('employees.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('assigned_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=50), server_default='Assigned', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false', index=True)
    )

    # 6. Create hr_certifications
    op.create_table(
        'hr_certifications',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE', use_alter=True, name='fk_org_id'), nullable=True, index=True),
        sa.Column('certification_name', sa.String(length=255), nullable=False),
        sa.Column('related_course_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('hr_courses.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('issuing_body', sa.String(length=255), nullable=False),
        sa.Column('validity_period_months', sa.Integer(), server_default='12', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false', index=True)
    )

    # 7. Create hr_employee_certifications
    op.create_table(
        'hr_employee_certifications',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id', ondelete='CASCADE', use_alter=True, name='fk_org_id'), nullable=True, index=True),
        sa.Column('employee_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('certification_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('hr_certifications.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('issued_at', sa.Date(), nullable=False),
        sa.Column('expires_at', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=50), server_default='Active', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, server_default='false', index=True)
    )


def downgrade() -> None:
    op.drop_table('hr_employee_certifications')
    op.drop_table('hr_certifications')
    op.drop_table('hr_course_enrollments')
    op.drop_table('hr_courses')
    op.drop_table('hr_benefit_life_events')
    op.drop_column('hr_benefit_enrollments', 'triggered_by')
    op.drop_column('hr_benefit_plans', 'plan_year')
