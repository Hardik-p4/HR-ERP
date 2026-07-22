from uuid import UUID
from typing import Optional, List, TYPE_CHECKING

if TYPE_CHECKING:
    from app.database.models.organization import Organization, Location
    from app.database.models.hr import Department, Designation, Shift, Attendance, Leave
    from app.database.models.talent import TrainingEnrollment, Performance
    from app.database.models.operation import Asset, Document, Notification
    from app.database.models.document import HRDocument
    from app.database.models.expense import HRTravelRequest, HRExpenseClaim
    from app.database.models.payroll import HRSalaryStructure, HRPayslip, HRCompensationRevision, HRGarnishment
    from app.database.models.compliance_pack import HREmployeeStatutoryID

from sqlalchemy import String, ForeignKey, Boolean, Table, Column, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

# Association table for Role <-> Permission (M:N)
role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
    Column("organization_id", ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True),
)

# Association table for Employee <-> Role (M:N)
employee_roles = Table(
    "employee_roles",
    Base.metadata,
    Column("employee_id", ForeignKey("employees.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("organization_id", ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True),
)


class Permission(Base, BaseDBModel):
    __tablename__ = "permissions"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Unique constraint per organization
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_permission_org_name"),
    )

    # Relationships
    organization: Mapped["Organization"] = relationship(back_populates="permissions")
    roles: Mapped[List["Role"]] = relationship(
        secondary=role_permissions,
        back_populates="permissions"
    )


class Role(Base, BaseDBModel):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Unique constraint per organization
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_role_org_name"),
    )

    # Relationships
    organization: Mapped["Organization"] = relationship(back_populates="roles")
    permissions: Mapped[List[Permission]] = relationship(
        secondary=role_permissions,
        back_populates="roles"
    )
    employees: Mapped[List["Employee"]] = relationship(
        secondary=employee_roles,
        back_populates="roles"
    )


class Employee(Base, BaseDBModel):
    __tablename__ = "employees"

    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    employment_status: Mapped[str] = mapped_column(String(50), default="Active", nullable=False)

    department_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    designation_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("designations.id", ondelete="SET NULL"), nullable=True, index=True)
    location_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True)
    shift_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("shifts.id", ondelete="SET NULL"), nullable=True, index=True)

    # Global compliance fields
    work_location: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    legal_entity_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="SET NULL"), nullable=True, index=True)
    country_code: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)

    # Job Architecture fields
    job_grade_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_job_grades.id", ondelete="SET NULL"), nullable=True, index=True)
    job_family_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_job_families.id", ondelete="SET NULL"), nullable=True, index=True)

    # Unique email per organization
    __table_args__ = (
        UniqueConstraint("organization_id", "email", name="uq_employee_org_email"),
    )

    # Relationships
    organization: Mapped["Organization"] = relationship(back_populates="employees", foreign_keys="[Employee.organization_id]")
    department: Mapped[Optional["Department"]] = relationship(back_populates="employees", foreign_keys=[department_id])
    designation: Mapped[Optional["Designation"]] = relationship(back_populates="employees")
    location: Mapped[Optional["Location"]] = relationship(back_populates="employees")
    shift: Mapped[Optional["Shift"]] = relationship(back_populates="employees")
    roles: Mapped[List[Role]] = relationship(
        secondary=employee_roles,
        back_populates="employees"
    )
    
    attendances: Mapped[List["Attendance"]] = relationship(back_populates="employee", cascade="all, delete-orphan")
    leaves: Mapped[List["Leave"]] = relationship(back_populates="employee", cascade="all, delete-orphan", foreign_keys="[Leave.employee_id]")
    payslips: Mapped[List["HRPayslip"]] = relationship(back_populates="employee", cascade="all, delete-orphan", foreign_keys="[HRPayslip.employee_id]")
    salary_structures: Mapped[List["HRSalaryStructure"]] = relationship(back_populates="employee", cascade="all, delete-orphan", foreign_keys="[HRSalaryStructure.employee_id]")
    garnishments: Mapped[List["HRGarnishment"]] = relationship(back_populates="employee", cascade="all, delete-orphan", foreign_keys="[HRGarnishment.employee_id]")
    enrollments: Mapped[List["TrainingEnrollment"]] = relationship(back_populates="employee", cascade="all, delete-orphan")
    reviews: Mapped[List["Performance"]] = relationship(back_populates="employee", cascade="all, delete-orphan", foreign_keys="[Performance.employee_id]")
    given_reviews: Mapped[List["Performance"]] = relationship(back_populates="reviewer", cascade="all, delete-orphan", foreign_keys="[Performance.reviewer_id]")
    assets: Mapped[List["Asset"]] = relationship(back_populates="assigned_employee")
    documents: Mapped[List["Document"]] = relationship(back_populates="employee", cascade="all, delete-orphan")
    hr_documents: Mapped[List["HRDocument"]] = relationship(back_populates="employee", cascade="all, delete-orphan", foreign_keys="[HRDocument.employee_id]")
    notifications: Mapped[List["Notification"]] = relationship(back_populates="employee", cascade="all, delete-orphan")
    travel_requests: Mapped[List["HRTravelRequest"]] = relationship(back_populates="employee", cascade="all, delete-orphan", foreign_keys="[HRTravelRequest.employee_id]")
    expense_claims: Mapped[List["HRExpenseClaim"]] = relationship(back_populates="employee", cascade="all, delete-orphan", foreign_keys="[HRExpenseClaim.employee_id]")
    employee_statutory_ids: Mapped[List["HREmployeeStatutoryID"]] = relationship(back_populates="employee", cascade="all, delete-orphan")
    job_grade: Mapped[Optional["HRJobGrade"]] = relationship()
    job_family: Mapped[Optional["HRJobFamily"]] = relationship()

    def has_permission(self, permission_name: str) -> bool:
        """Helper to check if employee has a permission in any assigned role."""
        for role in self.roles:
            for perm in role.permissions:
                if perm.name == permission_name:
                    return True
        return False
