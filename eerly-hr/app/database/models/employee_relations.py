from datetime import date, datetime, timezone
from uuid import UUID
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.document import HRDocument
    from app.database.models.talent import HRPIP
    from app.database.models.compliance_pack import HRPackFilingTemplate


class HRGrievance(Base, BaseDBModel):
    __tablename__ = "hr_grievances"

    filed_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    anonymity_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)  # Harassment, Policy violation, Compensation, Other
    description: Mapped[str] = mapped_column(String(2000), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, Under Investigation, Resolved, Closed

    # Relationships
    filer: Mapped[Optional["Employee"]] = relationship(foreign_keys=[filed_by])


class HRERCase(Base, BaseDBModel):
    __tablename__ = "hr_er_cases"

    grievance_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_grievances.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_involved_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_investigator_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(50), default="Open", nullable=False)  # Open, Investigating, Resolved, Closed
    resolution_summary: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)

    # Relationships
    grievance: Mapped[Optional[HRGrievance]] = relationship(foreign_keys=[grievance_id])
    employee_involved: Mapped["Employee"] = relationship(foreign_keys=[employee_involved_id])
    assigned_investigator: Mapped[Optional["Employee"]] = relationship(foreign_keys=[assigned_investigator_id])


class HRDisciplinaryAction(Base, BaseDBModel):
    __tablename__ = "hr_disciplinary_actions"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(100), nullable=False)  # Verbal Warning, Written Warning, Final Warning, Termination
    reason: Mapped[str] = mapped_column(String(2000), nullable=False)
    issued_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    related_case_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_er_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    pip_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_pips.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    issuer: Mapped["Employee"] = relationship(foreign_keys=[issued_by])
    related_case: Mapped[Optional[HRERCase]] = relationship(foreign_keys=[related_case_id])
    pip: Mapped[Optional["HRPIP"]] = relationship()


class HRInvestigationRecord(Base, BaseDBModel):
    __tablename__ = "hr_investigation_records"

    case_id: Mapped[UUID] = mapped_column(ForeignKey("hr_er_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    note_type: Mapped[str] = mapped_column(String(50), nullable=False)  # Interview, Finding, General
    content: Mapped[str] = mapped_column(String(4000), nullable=False)
    recorded_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    case: Mapped[HRERCase] = relationship(foreign_keys=[case_id])
    recorder: Mapped["Employee"] = relationship(foreign_keys=[recorded_by])


class HRUnionRelationsRecord(Base, BaseDBModel):
    __tablename__ = "hr_union_relations_records"

    matter_description: Mapped[str] = mapped_column(String(2000), nullable=False)
    meeting_date: Mapped[date] = mapped_column(Date, nullable=False)
    participants: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    agreement_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class HRWhistleblowerReport(Base, BaseDBModel):
    __tablename__ = "hr_whistleblower_reports"

    filer_employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(2000), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="New", nullable=False)  # New, Under Review, Handled, Closed
    handled_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    filer: Mapped[Optional["Employee"]] = relationship(foreign_keys=[filer_employee_id])
    handler: Mapped[Optional["Employee"]] = relationship(foreign_keys=[handled_by])


class HRComplianceObligation(Base, BaseDBModel):
    __tablename__ = "hr_compliance_obligations"

    country_code: Mapped[str] = mapped_column(String(10), nullable=False)
    obligation_name: Mapped[str] = mapped_column(String(255), nullable=False)
    recurrence_rule: Mapped[str] = mapped_column(String(50), nullable=False)  # Monthly, Annual
    next_due_date: Mapped[date] = mapped_column(Date, nullable=False)
    pack_filing_template_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_pack_filing_templates.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    pack_filing_template: Mapped[Optional["HRPackFilingTemplate"]] = relationship(foreign_keys=[pack_filing_template_id])


class HRComplianceCompletion(Base, BaseDBModel):
    __tablename__ = "hr_compliance_completions"

    obligation_id: Mapped[UUID] = mapped_column(ForeignKey("hr_compliance_obligations.id", ondelete="CASCADE"), nullable=False, index=True)
    period_covered: Mapped[str] = mapped_column(String(100), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_reference: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_documents.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    obligation: Mapped[HRComplianceObligation] = relationship(foreign_keys=[obligation_id])
    completer: Mapped["Employee"] = relationship(foreign_keys=[completed_by])


class HREEOPrivacyRequest(Base, BaseDBModel):
    __tablename__ = "hr_eeo_privacy_requests"

    request_type: Mapped[str] = mapped_column(String(100), nullable=False)  # EEO Report, GDPR Access, GDPR Deletion
    requested_by_or_subject: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, Processing, Fulfilled, Denied
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    fulfilled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class HRWorkAuthorizationRecord(Base, BaseDBModel):
    __tablename__ = "hr_work_authorization_records"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(String(50), nullable=False)  # Pending, Verified, Expired, Rejected
    document_reference: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_documents.id", ondelete="SET NULL"), nullable=True, index=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
