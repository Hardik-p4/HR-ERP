from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.organization import Organization


# --- Pulse Surveys ---
class HRSurveyDefinition(Base, BaseDBModel):
    __tablename__ = "hr_survey_definitions"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    questions: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False)  # List of questions
    schedule_start: Mapped[date] = mapped_column(Date, nullable=False)
    schedule_end: Mapped[date] = mapped_column(Date, nullable=False)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    responses: Mapped[List["HRSurveyResponse"]] = relationship(back_populates="survey", cascade="all, delete-orphan")


class HRSurveyResponse(Base, BaseDBModel):
    __tablename__ = "hr_survey_responses"

    survey_id: Mapped[UUID] = mapped_column(ForeignKey("hr_survey_definitions.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    responses: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)  # Answers dict

    # Relationships
    survey: Mapped[HRSurveyDefinition] = relationship(back_populates="responses")
    employee: Mapped[Optional["Employee"]] = relationship(foreign_keys=[employee_id])


# --- Kudos & Peer Recognition ---
class HRKudosRecord(Base, BaseDBModel):
    __tablename__ = "hr_kudos_records"

    sender_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    message: Mapped[str] = mapped_column(String(1000), nullable=False)
    category_tag: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Teamwork, Innovation, etc.

    # Relationships
    sender: Mapped["Employee"] = relationship(foreign_keys=[sender_employee_id])
    recipient: Mapped["Employee"] = relationship(foreign_keys=[recipient_employee_id])


# --- AI Helpdesk ---
class HRHelpdeskTicket(Base, BaseDBModel):
    __tablename__ = "hr_helpdesk_tickets"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    question: Mapped[str] = mapped_column(String(2000), nullable=False)
    agent_response: Mapped[Optional[str]] = mapped_column(String(4000), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="Open", nullable=False)  # Open, Resolved, Closed, Escalated
    escalated_to: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    assignee: Mapped[Optional["Employee"]] = relationship(foreign_keys=[escalated_to])


# --- Global Mobility & Immigration ---
class HRVisaRecord(Base, BaseDBModel):
    __tablename__ = "hr_visa_records"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    visa_type: Mapped[str] = mapped_column(String(100), nullable=False)  # H-1B, L-1, Green Card, etc.
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Active", nullable=False)  # Active, Expired, Renewal Pending

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])


class HRRelocationRequest(Base, BaseDBModel):
    __tablename__ = "hr_relocation_requests"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    from_location: Mapped[str] = mapped_column(String(255), nullable=False)
    to_location: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Draft", nullable=False)  # Draft, Submitted, Approved, Rejected
    cost_estimate: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    
    source_legal_entity_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="SET NULL"), nullable=True, index=True)
    destination_legal_entity_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="SET NULL"), nullable=True, index=True)
    destination_country_code: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    source_legal_entity: Mapped[Optional["HRLegalEntity"]] = relationship(foreign_keys=[source_legal_entity_id])
    destination_legal_entity: Mapped[Optional["HRLegalEntity"]] = relationship(foreign_keys=[destination_legal_entity_id])


# --- Benefits Administration ---
class HRBenefitPlan(Base, BaseDBModel):
    __tablename__ = "hr_benefit_plans"

    plan_name: Mapped[str] = mapped_column(String(255), nullable=False)
    plan_type: Mapped[str] = mapped_column(String(100), nullable=False)  # Health, Retirement, Other
    plan_year: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # e.g., 2026
    description: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    open_enrollment_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    open_enrollment_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="Active", nullable=False)  # Active, Inactive
    
    compliance_pack_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_compliance_packs.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    enrollments: Mapped[List["HRBenefitEnrollment"]] = relationship(back_populates="plan", cascade="all, delete-orphan")
    compliance_pack: Mapped[Optional["HRCompliancePack"]] = relationship()


class HRBenefitEnrollment(Base, BaseDBModel):
    __tablename__ = "hr_benefit_enrollments"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("hr_benefit_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    dependents: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)  # Structured dependents list
    status: Mapped[str] = mapped_column(String(50), default="Enrolled", nullable=False)  # Not Enrolled, Pending Selection, Enrolled, Pending Change, Terminated
    triggered_by: Mapped[Optional[str]] = mapped_column(String(50), default="Open Enrollment", nullable=True)  # Open Enrollment, Life Event, Initial Hire

    # Relationships
    plan: Mapped[HRBenefitPlan] = relationship(back_populates="enrollments")
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])


class HRBenefitLifeEvent(Base, BaseDBModel):
    __tablename__ = "hr_benefit_life_events"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)  # Marriage, Childbirth, Divorce, Loss of Other Coverage
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    special_window_end: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Approved", nullable=False)  # Reported, Approved, Expired

    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])


# --- Contingent Workforce ---
class HRContingentWorker(Base, BaseDBModel):
    __tablename__ = "hr_contingent_workers"

    worker_type: Mapped[str] = mapped_column(String(100), nullable=False)  # Contractor, Vendor, Temp
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    agency_vendor: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contract_start: Mapped[date] = mapped_column(Date, nullable=False)
    contract_end: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Active", nullable=False)  # Active, Converted, Terminated
    converted_employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    clra_engagement_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_contract_labour_engagements.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    converted_employee: Mapped[Optional["Employee"]] = relationship(foreign_keys=[converted_employee_id])
    sows: Mapped[List["HRStatementOfWork"]] = relationship(back_populates="worker", cascade="all, delete-orphan")
    clra_engagement: Mapped[Optional["HRContractLabourEngagement"]] = relationship()


class HRStatementOfWork(Base, BaseDBModel):
    __tablename__ = "hr_statements_of_work"

    contingent_worker_id: Mapped[UUID] = mapped_column(ForeignKey("hr_contingent_workers.id", ondelete="CASCADE"), nullable=False, index=True)
    sow_reference: Mapped[str] = mapped_column(String(100), nullable=False)
    scope: Mapped[str] = mapped_column(String(2000), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Active", nullable=False)  # Active, Completed, Terminated

    # Relationships
    worker: Mapped[HRContingentWorker] = relationship(back_populates="sows")


# --- Fleet Management ---
class HRFleetVehicle(Base, BaseDBModel):
    __tablename__ = "hr_fleet_vehicles"

    registration: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    assigned_employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(50), default="Active", nullable=False)  # Active, Maintenance, Retired

    # Relationships
    assigned_employee: Mapped[Optional["Employee"]] = relationship(foreign_keys=[assigned_employee_id])
    maintenance_records: Mapped[List["HRFleetMaintenanceRecord"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")


class HRFleetMaintenanceRecord(Base, BaseDBModel):
    __tablename__ = "hr_fleet_maintenance_records"

    vehicle_id: Mapped[UUID] = mapped_column(ForeignKey("hr_fleet_vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    # Relationships
    vehicle: Mapped[HRFleetVehicle] = relationship(back_populates="maintenance_records")
