from datetime import date, datetime, timezone
from uuid import UUID
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.document import HRDocument


class HRSafetyIncident(Base, BaseDBModel):
    __tablename__ = "hr_safety_incidents"

    reported_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_date: Mapped[date] = mapped_column(Date, nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    severity: Mapped[str] = mapped_column(String(50), nullable=False)  # Low, Medium, High
    witnesses: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    attachment_document_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_documents.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    reporter: Mapped["Employee"] = relationship(foreign_keys=[reported_by])
    attachment: Mapped[Optional["HRDocument"]] = relationship(foreign_keys=[attachment_document_id])


class HROccupationalHealthCase(Base, BaseDBModel):
    __tablename__ = "hr_occupational_health_cases"

    incident_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_safety_incidents.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    case_status: Mapped[str] = mapped_column(String(50), default="Open", nullable=False)  # Open, In Progress, Closed
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    confidentiality_tier: Mapped[str] = mapped_column(String(50), default="Strictest", nullable=False)
    medical_document_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_documents.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    incident: Mapped[Optional[HRSafetyIncident]] = relationship(foreign_keys=[incident_id])
    medical_document: Mapped[Optional["HRDocument"]] = relationship(foreign_keys=[medical_document_id])


class HRRehabCase(Base, BaseDBModel):
    __tablename__ = "hr_rehab_cases"

    occupational_health_case_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_occupational_health_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default="Open", nullable=False)  # Open, In Progress, Closed
    expected_duration: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    occupational_health_case: Mapped[Optional[HROccupationalHealthCase]] = relationship(foreign_keys=[occupational_health_case_id])
    return_to_work_plans: Mapped[List["HRReturnToWorkPlan"]] = relationship(back_populates="rehab_case", cascade="all, delete-orphan")


class HRReturnToWorkPlan(Base, BaseDBModel):
    __tablename__ = "hr_return_to_work_plans"

    rehab_case_id: Mapped[UUID] = mapped_column(ForeignKey("hr_rehab_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    schedule: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False)
    current_stage: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Relationships
    rehab_case: Mapped[HRRehabCase] = relationship(back_populates="return_to_work_plans")


class HRAccommodationRequest(Base, BaseDBModel):
    __tablename__ = "hr_accommodation_requests"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    request_description: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Requested", nullable=False)  # Requested, Approved, Denied, Implemented
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    decided_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    decider: Mapped[Optional["Employee"]] = relationship(foreign_keys=[decided_by])


class HRFitnessForDutyCertification(Base, BaseDBModel):
    __tablename__ = "hr_fitness_for_duty_certifications"

    rehab_case_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_rehab_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    certified_at: Mapped[date] = mapped_column(Date, nullable=False)
    certifying_source: Mapped[str] = mapped_column(String(255), nullable=False)
    clearance_status: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g. Cleared, Conditional, Not Cleared

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    rehab_case: Mapped[Optional[HRRehabCase]] = relationship(foreign_keys=[rehab_case_id])


class HRWorkersCompClaim(Base, BaseDBModel):
    __tablename__ = "hr_workers_comp_claims"

    incident_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_safety_incidents.id", ondelete="SET NULL"), nullable=True, index=True)
    case_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_occupational_health_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    claim_reference: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    filed_at: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Filed", nullable=False)  # e.g. Filed, Under Review, Approved, Denied
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    incident: Mapped[Optional[HRSafetyIncident]] = relationship(foreign_keys=[incident_id])
    case: Mapped[Optional[HROccupationalHealthCase]] = relationship(foreign_keys=[case_id])


class HRErgonomicAssessmentRequest(Base, BaseDBModel):
    __tablename__ = "hr_ergonomic_assessment_requests"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Requested", nullable=False)  # Requested, Scheduled, Completed, Cancelled
    assessed_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    recommendations: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    assessor: Mapped[Optional["Employee"]] = relationship(foreign_keys=[assessed_by])


class HREAPReferral(Base, BaseDBModel):
    __tablename__ = "hr_eap_referrals"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    referred_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    referred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Referred", nullable=False)  # Referred, In Progress, Closed

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    referrer: Mapped["Employee"] = relationship(foreign_keys=[referred_by])
