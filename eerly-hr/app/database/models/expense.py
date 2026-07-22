from datetime import date, datetime, timezone
from uuid import UUID
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.hr import Designation
    from app.database.models.document import HRDocument

from sqlalchemy import String, Date, DateTime, ForeignKey, Numeric, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

class HRTravelRequest(Base, BaseDBModel):
    __tablename__ = "hr_travel_requests"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    destination: Mapped[str] = mapped_column(String(255), nullable=False)
    destination_tier: Mapped[str] = mapped_column(String(50), nullable=False, default="Domestic")
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    purpose: Mapped[str] = mapped_column(String(500), nullable=False)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="Pending")  # Pending, Approved, Rejected
    approved_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id])
    approver: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[approved_by])


class HRPerDiemPolicy(Base, BaseDBModel):
    __tablename__ = "hr_per_diem_policies"

    designation_id: Mapped[UUID] = mapped_column(ForeignKey("designations.id", ondelete="CASCADE"), nullable=False, index=True)
    destination_tier: Mapped[str] = mapped_column(String(50), nullable=False)  # Domestic, International
    daily_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")

    # Relationships
    designation: Mapped["Designation"] = relationship("Designation")


class HRExpenseClaim(Base, BaseDBModel):
    __tablename__ = "hr_expense_claims"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    travel_request_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_travel_requests.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="Pending")  # Pending, Approved, Finance-Approved, Rejected, Reimbursed
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    approved_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    finance_approved_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    reimbursement_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    reimbursement_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id])
    travel_request: Mapped[Optional[HRTravelRequest]] = relationship("HRTravelRequest")
    line_items: Mapped[List["HRExpenseLineItem"]] = relationship("HRExpenseLineItem", back_populates="claim", cascade="all, delete-orphan")
    policy_flags: Mapped[List["HRExpensePolicyFlag"]] = relationship("HRExpensePolicyFlag", back_populates="claim", cascade="all, delete-orphan")


class HRExpenseLineItem(Base, BaseDBModel):
    __tablename__ = "hr_expense_line_items"

    claim_id: Mapped[UUID] = mapped_column(ForeignKey("hr_expense_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)  # Meals, Lodging, Transport, Other
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    converted_base_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False, default=1.0)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    receipt_reference: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_documents.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    claim: Mapped[HRExpenseClaim] = relationship("HRExpenseClaim", back_populates="line_items")
    receipt: Mapped[Optional["HRDocument"]] = relationship("HRDocument")


class HRExpensePolicyFlag(Base, BaseDBModel):
    __tablename__ = "hr_expense_policy_flags"

    claim_id: Mapped[UUID] = mapped_column(ForeignKey("hr_expense_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    line_item_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_expense_line_items.id", ondelete="CASCADE"), nullable=True, index=True)
    flag_type: Mapped[str] = mapped_column(String(50), nullable=False)  # over_limit, missing_receipt, possible_duplicate
    flagged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resolved_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    resolution_note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Relationships
    claim: Mapped[HRExpenseClaim] = relationship("HRExpenseClaim", back_populates="policy_flags")
    resolver: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[resolved_by])


class HRCorporateCardTransaction(Base, BaseDBModel):
    __tablename__ = "hr_corporate_card_transactions"

    date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    merchant: Mapped[str] = mapped_column(String(255), nullable=False)
    matched_claim_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_expense_claims.id", ondelete="SET NULL"), nullable=True, index=True)
    cardholder_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Relationships
    matched_claim: Mapped[Optional[HRExpenseClaim]] = relationship("HRExpenseClaim")
