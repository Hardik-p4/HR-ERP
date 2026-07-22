from datetime import date, datetime, timezone
from uuid import UUID
from decimal import Decimal
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from sqlalchemy import String, Date, DateTime, ForeignKey, Numeric, Boolean, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.hr import Designation

class HRSalaryStructure(Base, BaseDBModel):
    __tablename__ = "hr_salary_structures"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    basic: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    hra: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    allowances: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    bonus: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", back_populates="salary_structures", foreign_keys=[employee_id])


class HRStatutoryRule(Base, BaseDBModel):
    __tablename__ = "hr_statutory_rules"

    rule_type: Mapped[str] = mapped_column(String(50), nullable=False)  # PF, ESI, TDS
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="IN")
    rate: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)  # rate percentage e.g. 0.12 for 12%
    slab_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class HRTaxSlab(Base, BaseDBModel):
    __tablename__ = "hr_tax_slabs"

    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="IN")
    income_from: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    income_to: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    rate: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)  # tax rate e.g. 0.05 for 5%
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class HRPayrollRun(Base, BaseDBModel):
    __tablename__ = "hr_payroll_runs"

    pay_period: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    run_status: Mapped[str] = mapped_column(String(50), nullable=False, default="Draft")  # Draft, Processing, Completed, Failed
    run_date: Mapped[date] = mapped_column(Date, nullable=False)
    triggered_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)

    # Relationships
    payslips: Mapped[List["HRPayslip"]] = relationship("HRPayslip", back_populates="payroll_run", cascade="all, delete-orphan")


class HRPayslip(Base, BaseDBModel):
    __tablename__ = "hr_payslips"

    payroll_run_id: Mapped[UUID] = mapped_column(ForeignKey("hr_payroll_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    
    gross_pay: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_deductions: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    net_pay: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")

    # Breakdown details
    basic: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    hra: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    allowances: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    pf_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    esi_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    tds_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    garnishments_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)

    # India Compliance Extensions
    pt_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    lwf_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    bonus_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    gratuity_provision: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    employer_pf_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    employer_esi_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)

    # Relationships
    payroll_run: Mapped[HRPayrollRun] = relationship("HRPayrollRun", back_populates="payslips")
    employee: Mapped["Employee"] = relationship("Employee", back_populates="payslips", foreign_keys=[employee_id])


class HRCompensationRevision(Base, BaseDBModel):
    __tablename__ = "hr_compensation_revisions"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    old_structure_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_salary_structures.id", ondelete="SET NULL"), nullable=True, index=True)
    new_structure_id: Mapped[UUID] = mapped_column(ForeignKey("hr_salary_structures.id", ondelete="RESTRICT"), nullable=False, index=True)
    approval_status: Mapped[str] = mapped_column(String(50), nullable=False, default="Pending")  # Pending, Approved, Rejected
    approved_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id])
    approver: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[approved_by])
    old_structure: Mapped[Optional[HRSalaryStructure]] = relationship("HRSalaryStructure", foreign_keys=[old_structure_id])
    new_structure: Mapped[HRSalaryStructure] = relationship("HRSalaryStructure", foreign_keys=[new_structure_id])


class HRGarnishment(Base, BaseDBModel):
    __tablename__ = "hr_garnishments"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(100), nullable=False)  # Court order, Loan recovery, etc.
    amount_or_percentage: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_percentage: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", back_populates="garnishments", foreign_keys=[employee_id])
