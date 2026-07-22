from datetime import date, time, datetime
from uuid import UUID
from typing import Optional, List
from decimal import Decimal
from sqlalchemy import String, Date, Time, DateTime, ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

class Department(Base, BaseDBModel):
    __tablename__ = "departments"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    manager_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    organization: Mapped["Organization"] = relationship(back_populates="departments")
    manager: Mapped[Optional["Employee"]] = relationship(foreign_keys=[manager_id])
    employees: Mapped[List["Employee"]] = relationship(back_populates="department", foreign_keys="[Employee.department_id]")


class Designation(Base, BaseDBModel):
    __tablename__ = "designations"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    job_grade_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_job_grades.id", ondelete="SET NULL"), nullable=True, index=True)
    job_family_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_job_families.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employees: Mapped[List["Employee"]] = relationship(back_populates="designation")
    job_grade: Mapped[Optional["HRJobGrade"]] = relationship()
    job_family: Mapped[Optional["HRJobFamily"]] = relationship()


class Shift(Base, BaseDBModel):
    __tablename__ = "shifts"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)

    # Relationships
    employees: Mapped[List["Employee"]] = relationship(back_populates="shift")


class Attendance(Base, BaseDBModel):
    __tablename__ = "attendances"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    clock_in: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    clock_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="Present")  # Present, Late, Absent, Half-Day

    # Constraints
    __table_args__ = (
        UniqueConstraint("employee_id", "date", name="uq_attendance_emp_date"),
    )

    # Relationships
    employee: Mapped["Employee"] = relationship(back_populates="attendances")


class Leave(Base, BaseDBModel):
    __tablename__ = "leaves"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_type: Mapped[str] = mapped_column(String(50), nullable=False)  # Sick, Annual, Unpaid, Parental
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="Pending")  # Pending, Approved, Rejected
    approved_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    current_approval_step: Mapped[int] = mapped_column(default=0, nullable=False)
    pending_approver_role: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(back_populates="leaves", foreign_keys=[employee_id])
    approver: Mapped[Optional["Employee"]] = relationship(foreign_keys=[approved_by])

