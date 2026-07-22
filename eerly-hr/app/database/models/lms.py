from datetime import date, datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from uuid import UUID
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, Integer, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.talent_lifecycle_compliance import HRSkill


class HRCourse(Base, BaseDBModel):
    __tablename__ = "hr_courses"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duration: Mapped[str] = mapped_column(String(50), nullable=False)
    delivery_mode: Mapped[str] = mapped_column(String(50), default="E-Learning", nullable=False)  # In-Person, E-Learning, Blended
    content_reference: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    skill_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_skills.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    enrollments: Mapped[List["HRCourseEnrollment"]] = relationship(back_populates="course", cascade="all, delete-orphan")
    certifications: Mapped[List["HRCertification"]] = relationship(back_populates="related_course")
    skill: Mapped[Optional["HRSkill"]] = relationship()


class HRCourseEnrollment(Base, BaseDBModel):
    __tablename__ = "hr_course_enrollments"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id: Mapped[UUID] = mapped_column(ForeignKey("hr_courses.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="Assigned", nullable=False)  # Assigned, In Progress, Completed, Overdue

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    course: Mapped[HRCourse] = relationship(back_populates="enrollments")
    assigner: Mapped[Optional["Employee"]] = relationship(foreign_keys=[assigned_by])


class HRCertification(Base, BaseDBModel):
    __tablename__ = "hr_certifications"

    certification_name: Mapped[str] = mapped_column(String(255), nullable=False)
    related_course_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_courses.id", ondelete="SET NULL"), nullable=True, index=True)
    issuing_body: Mapped[str] = mapped_column(String(255), nullable=False)
    validity_period_months: Mapped[int] = mapped_column(Integer, default=12, nullable=False)

    # Relationships
    related_course: Mapped[Optional[HRCourse]] = relationship(back_populates="certifications")
    employee_certifications: Mapped[List["HREmployeeCertification"]] = relationship(back_populates="certification", cascade="all, delete-orphan")


class HREmployeeCertification(Base, BaseDBModel):
    __tablename__ = "hr_employee_certifications"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    certification_id: Mapped[UUID] = mapped_column(ForeignKey("hr_certifications.id", ondelete="CASCADE"), nullable=False, index=True)
    issued_at: Mapped[date] = mapped_column(Date, nullable=False)
    expires_at: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Active", nullable=False)  # Active, Expired, Renewal Due

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    certification: Mapped[HRCertification] = relationship(back_populates="employee_certifications")
