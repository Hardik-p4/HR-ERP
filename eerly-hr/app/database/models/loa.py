from datetime import date, datetime, timezone
from uuid import UUID
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.document import HRDocument
    from app.database.models.health_safety import HRRehabCase
    from app.database.models.hr import Leave


class HRLoaCase(Base, BaseDBModel):
    __tablename__ = "hr_loa_cases"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    loa_type: Mapped[str] = mapped_column(String(100), nullable=False)  # Extended Medical, Disability, Statutory-Protected, Other
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="Requested", nullable=False)  # Requested, Approved, Active, Extended, Closed
    job_protection_status: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    linked_rehab_case_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_rehab_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    leave_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("leaves.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    linked_rehab_case: Mapped[Optional["HRRehabCase"]] = relationship(foreign_keys=[linked_rehab_case_id])
    leave: Mapped[Optional["Leave"]] = relationship(foreign_keys=[leave_id])
    documentations: Mapped[List["HRLoaDocumentation"]] = relationship(back_populates="loa_case", cascade="all, delete-orphan")
    extensions: Mapped[List["HRLoaExtension"]] = relationship(back_populates="loa_case", cascade="all, delete-orphan")


class HRLoaDocumentation(Base, BaseDBModel):
    __tablename__ = "hr_loa_documentation"

    loa_case_id: Mapped[UUID] = mapped_column(ForeignKey("hr_loa_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(String(100), nullable=False)  # medical certificate, statutory notice, etc.
    document_reference_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_documents.id", ondelete="SET NULL"), nullable=True, index=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    loa_case: Mapped[HRLoaCase] = relationship(back_populates="documentations")
    document_reference: Mapped[Optional["HRDocument"]] = relationship(foreign_keys=[document_reference_id])


class HRLoaExtension(Base, BaseDBModel):
    __tablename__ = "hr_loa_extensions"

    loa_case_id: Mapped[UUID] = mapped_column(ForeignKey("hr_loa_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_new_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Relationships
    loa_case: Mapped[HRLoaCase] = relationship(back_populates="extensions")
    approver: Mapped[Optional["Employee"]] = relationship(foreign_keys=[approved_by])
