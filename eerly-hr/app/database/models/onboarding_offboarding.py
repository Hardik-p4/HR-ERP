from datetime import date, datetime, timezone
from uuid import UUID
from typing import Optional, List
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, UniqueConstraint, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

class HROnboardingTemplate(Base, BaseDBModel):
    __tablename__ = "hr_onboarding_templates"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    applicable_department_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    applicable_designation_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("designations.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    department: Mapped[Optional["Department"]] = relationship()
    designation: Mapped[Optional["Designation"]] = relationship()
    tasks: Mapped[List["HROnboardingTemplateTask"]] = relationship(back_populates="template", cascade="all, delete-orphan")


class HROnboardingTemplateTask(Base, BaseDBModel):
    __tablename__ = "hr_onboarding_template_tasks"

    template_id: Mapped[UUID] = mapped_column(ForeignKey("hr_onboarding_templates.id", ondelete="CASCADE"), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    task_owner_role: Mapped[str] = mapped_column(String(50), nullable=False)  # New Hire, HR, IT, Manager
    task_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    template: Mapped[HROnboardingTemplate] = relationship(back_populates="tasks")


class HROnboardingInstance(Base, BaseDBModel):
    __tablename__ = "hr_onboarding_instances"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    template_id: Mapped[UUID] = mapped_column(ForeignKey("hr_onboarding_templates.id", ondelete="RESTRICT"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default="In Progress", nullable=False)  # In Progress, Completed
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    buddy_employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    template: Mapped[HROnboardingTemplate] = relationship()
    buddy: Mapped[Optional["Employee"]] = relationship(foreign_keys=[buddy_employee_id])
    tasks: Mapped[List["HROnboardingInstanceTask"]] = relationship(back_populates="instance", cascade="all, delete-orphan")


class HROnboardingInstanceTask(Base, BaseDBModel):
    __tablename__ = "hr_onboarding_instance_tasks"

    instance_id: Mapped[UUID] = mapped_column(ForeignKey("hr_onboarding_instances.id", ondelete="CASCADE"), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    task_owner_role: Mapped[str] = mapped_column(String(50), nullable=False)  # New Hire, HR, IT, Manager
    task_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, In Progress, Complete, Skipped
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Relationships
    instance: Mapped[HROnboardingInstance] = relationship(back_populates="tasks")
    completer: Mapped[Optional["Employee"]] = relationship()


class HROffboardingTemplate(Base, BaseDBModel):
    __tablename__ = "hr_offboarding_templates"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    applicable_department_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    applicable_designation_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("designations.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    department: Mapped[Optional["Department"]] = relationship()
    designation: Mapped[Optional["Designation"]] = relationship()
    tasks: Mapped[List["HROffboardingTemplateTask"]] = relationship(back_populates="template", cascade="all, delete-orphan")


class HROffboardingTemplateTask(Base, BaseDBModel):
    __tablename__ = "hr_offboarding_template_tasks"

    template_id: Mapped[UUID] = mapped_column(ForeignKey("hr_offboarding_templates.id", ondelete="CASCADE"), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    task_owner_role: Mapped[str] = mapped_column(String(50), nullable=False)  # New Hire, HR, IT, Manager
    task_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    template: Mapped[HROffboardingTemplate] = relationship(back_populates="tasks")


class HROffboardingInstance(Base, BaseDBModel):
    __tablename__ = "hr_offboarding_instances"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    template_id: Mapped[UUID] = mapped_column(ForeignKey("hr_offboarding_templates.id", ondelete="RESTRICT"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default="In Progress", nullable=False)  # In Progress, Completed
    initiated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    last_working_day: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(String(50), nullable=False)  # Resignation, Termination, Other

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    template: Mapped[HROffboardingTemplate] = relationship()
    tasks: Mapped[List["HROffboardingInstanceTask"]] = relationship(back_populates="instance", cascade="all, delete-orphan")
    exit_interview: Mapped[Optional["HRExitInterview"]] = relationship(back_populates="instance", cascade="all, delete-orphan")


class HROffboardingInstanceTask(Base, BaseDBModel):
    __tablename__ = "hr_offboarding_instance_tasks"

    instance_id: Mapped[UUID] = mapped_column(ForeignKey("hr_offboarding_instances.id", ondelete="CASCADE"), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    task_owner_role: Mapped[str] = mapped_column(String(50), nullable=False)  # New Hire, HR, IT, Manager
    task_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, In Progress, Complete, Skipped
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Relationships
    instance: Mapped[HROffboardingInstance] = relationship(back_populates="tasks")
    completer: Mapped[Optional["Employee"]] = relationship()


class HRExitInterview(Base, BaseDBModel):
    __tablename__ = "hr_exit_interviews"

    offboarding_instance_id: Mapped[UUID] = mapped_column(ForeignKey("hr_offboarding_instances.id", ondelete="CASCADE"), nullable=False, index=True)
    conducted_by_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    conducted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    structured_responses: Mapped[dict] = mapped_column(JSON, nullable=False)  # Dict of question-answers
    overall_sentiment: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Positive, Neutral, Negative

    # Relationships
    instance: Mapped[HROffboardingInstance] = relationship(back_populates="exit_interview")
    interviewer: Mapped["Employee"] = relationship()
