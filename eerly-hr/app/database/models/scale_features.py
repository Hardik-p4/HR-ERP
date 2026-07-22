from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID
from typing import Optional, List, Dict, Any
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

class HRSalaryAdvanceRequest(Base, BaseDBModel):
    __tablename__ = "hr_salary_advance_requests"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="Requested", nullable=False)  # Requested, Approved, Rejected, Disbursed, Recovered
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    recovery_plan: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)  # e.g., {"total_cycles": 3, "deducted_cycles": 0, "amount_per_cycle": 200.0}

    # Relationships
    employee: Mapped["Employee"] = relationship()


class HREarnedWageAccessRecord(Base, BaseDBModel):
    __tablename__ = "hr_earned_wage_access_records"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    period: Mapped[str] = mapped_column(String(20), nullable=False)  # YYYY-MM
    earned_to_date: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    accessed_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    accessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    employee: Mapped["Employee"] = relationship()


class HREmployeeLoan(Base, BaseDBModel):
    __tablename__ = "hr_employee_loans"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    loan_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    interest_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)
    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False)
    disbursed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    outstanding_balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    repayment_schedule: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)  # e.g., {"total_installments": 10, "paid_installments": 0, "installment_amount": 500.0}

    # Relationships
    employee: Mapped["Employee"] = relationship()


class HRWorkforceTransfer(Base, BaseDBModel):
    __tablename__ = "hr_workforce_transfers"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    from_legal_entity_id: Mapped[UUID] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="CASCADE"), nullable=False, index=True)
    to_legal_entity_id: Mapped[UUID] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="CASCADE"), nullable=False, index=True)
    transfer_date: Mapped[date] = mapped_column(Date, nullable=False)
    transfer_type: Mapped[str] = mapped_column(String(50), nullable=False)  # Bulk Transfer, Restructuring, Individual
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, Completed, Rejected

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    from_legal_entity: Mapped["HRLegalEntity"] = relationship(foreign_keys=[from_legal_entity_id])
    to_legal_entity: Mapped["HRLegalEntity"] = relationship(foreign_keys=[to_legal_entity_id])


class HROrgUnitChange(Base, BaseDBModel):
    __tablename__ = "hr_org_unit_changes"

    old_structure_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    new_structure_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class HRAlumniRecord(Base, BaseDBModel):
    __tablename__ = "hr_alumni_records"

    former_employee_reference: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    last_role: Mapped[str] = mapped_column(String(100), nullable=False)
    last_department: Mapped[str] = mapped_column(String(100), nullable=False)
    departure_date: Mapped[date] = mapped_column(Date, nullable=False)
    rehire_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    alumni_network_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    former_employee: Mapped["Employee"] = relationship()


class HRInternalOpportunity(Base, BaseDBModel):
    __tablename__ = "hr_internal_opportunities"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(100), nullable=False)  # Open Role, Gig, Mentorship, Project
    department_id: Mapped[UUID] = mapped_column(ForeignKey("departments.id", ondelete="CASCADE"), nullable=False, index=True)
    required_skills: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)  # List of skill names/IDs
    status: Mapped[str] = mapped_column(String(50), default="Open", nullable=False)  # Open, Filled, Closed

    # Relationships
    department: Mapped["Department"] = relationship()


class HRMarketplaceMatch(Base, BaseDBModel):
    __tablename__ = "hr_marketplace_matches"

    opportunity_id: Mapped[UUID] = mapped_column(ForeignKey("hr_internal_opportunities.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    match_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    employee_expressed_interest: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    opportunity: Mapped[HRInternalOpportunity] = relationship()
    employee: Mapped["Employee"] = relationship()
