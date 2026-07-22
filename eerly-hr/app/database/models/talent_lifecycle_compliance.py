from datetime import date, datetime, timezone
from uuid import UUID
from typing import Optional, List
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, UniqueConstraint, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

class HRPoshCommitteeMember(Base, BaseDBModel):
    __tablename__ = "hr_posh_committee_members"

    legal_entity_id: Mapped[UUID] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    role_on_committee: Mapped[str] = mapped_column(String(50), nullable=False)  # Presiding Officer, Member, External Member
    term_start: Mapped[date] = mapped_column(Date, nullable=False)
    term_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Relationships
    legal_entity: Mapped["HRLegalEntity"] = relationship()
    employee: Mapped["Employee"] = relationship()


class HRPoshComplaint(Base, BaseDBModel):
    __tablename__ = "hr_posh_complaints"

    filed_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    respondent_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    filed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Received", nullable=False)  # Received, Inquiry, Report Submitted, Closed
    inquiry_deadline: Mapped[date] = mapped_column(Date, nullable=False)  # filed_at + 90 days
    outcome: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)

    # Relationships
    filer: Mapped[Optional["Employee"]] = relationship(foreign_keys=[filed_by])
    respondent: Mapped["Employee"] = relationship(foreign_keys=[respondent_employee_id])
    committee_members: Mapped[List["HRPoshComplaintCommitteeMember"]] = relationship(back_populates="complaint", cascade="all, delete-orphan")


class HRPoshComplaintCommitteeMember(Base, BaseDBModel):
    __tablename__ = "hr_posh_complaint_committee_members"

    complaint_id: Mapped[UUID] = mapped_column(ForeignKey("hr_posh_complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)

    # Relationships
    complaint: Mapped[HRPoshComplaint] = relationship(back_populates="committee_members")
    employee: Mapped["Employee"] = relationship()


class HRPoshAnnualTraining(Base, BaseDBModel):
    __tablename__ = "hr_posh_annual_trainings"

    legal_entity_id: Mapped[UUID] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="CASCADE"), nullable=False, index=True)
    training_year: Mapped[int] = mapped_column(Integer, nullable=False)
    employees_trained_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, Completed
    filing_status: Mapped[str] = mapped_column(String(50), default="Not Filed", nullable=False)  # Not Filed, Filed

    # Relationships
    legal_entity: Mapped["HRLegalEntity"] = relationship()


class HRContractLabourEngagement(Base, BaseDBModel):
    __tablename__ = "hr_contract_labour_engagements"

    legal_entity_id: Mapped[UUID] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="CASCADE"), nullable=False, index=True)
    principal_employer_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    contractor_name: Mapped[str] = mapped_column(String(255), nullable=False)
    contractor_license_number: Mapped[str] = mapped_column(String(255), nullable=False)
    workers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    engagement_start: Mapped[date] = mapped_column(Date, nullable=False)
    engagement_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Relationships
    legal_entity: Mapped["HRLegalEntity"] = relationship()


class HRDpdpConsentRecord(Base, BaseDBModel):
    __tablename__ = "hr_dpdp_consent_records"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_purpose: Mapped[str] = mapped_column(String(100), nullable=False)  # Payroll Processing, Background Verification, Benefits Administration
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    consent_version: Mapped[str] = mapped_column(String(50), default="1.0", nullable=False)
    withdrawn_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship()


class HRDpdpBreachLog(Base, BaseDBModel):
    __tablename__ = "hr_dpdp_breach_logs"

    date_identified: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    affected_data_categories: Mapped[dict] = mapped_column(JSON, nullable=False)  # JSON list of categories
    status: Mapped[str] = mapped_column(String(50), default="Under Investigation", nullable=False)  # Under Investigation, Containment, Notified, Resolved
    notification_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class HRJobGrade(Base, BaseDBModel):
    __tablename__ = "hr_job_grades"

    grade_name: Mapped[str] = mapped_column(String(100), nullable=False)
    grade_level: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class HRJobFamily(Base, BaseDBModel):
    __tablename__ = "hr_job_families"

    family_name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class HRSkill(Base, BaseDBModel):
    __tablename__ = "hr_skills"

    skill_name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # Technical, Behavioral, Domain


class HRDesignationSkill(Base, BaseDBModel):
    __tablename__ = "hr_designation_skills"

    designation_id: Mapped[UUID] = mapped_column(ForeignKey("designations.id", ondelete="CASCADE"), primary_key=True, index=True)
    skill_id: Mapped[UUID] = mapped_column(ForeignKey("hr_skills.id", ondelete="CASCADE"), primary_key=True, index=True)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    designation: Mapped["Designation"] = relationship()
    skill: Mapped[HRSkill] = relationship()


class HREmployeeSkill(Base, BaseDBModel):
    __tablename__ = "hr_employee_skills"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id: Mapped[UUID] = mapped_column(ForeignKey("hr_skills.id", ondelete="CASCADE"), nullable=False, index=True)
    proficiency_level: Mapped[str] = mapped_column(String(50), nullable=False)  # Beginner, Intermediate, Expert
    self_assessed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    manager_validated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    employee: Mapped["Employee"] = relationship()
    skill: Mapped[HRSkill] = relationship()


class HRBackgroundVerificationCheck(Base, BaseDBModel):
    __tablename__ = "hr_background_verification_checks"

    candidate_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_candidates.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    check_type: Mapped[str] = mapped_column(String(100), nullable=False)  # Education, Employment, Criminal, Reference, Other
    vendor_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, In Progress, Cleared, Flagged
    initiated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    result_summary: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)
    report_document_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_documents.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    candidate: Mapped[Optional["HRCandidate"]] = relationship()
    employee: Mapped[Optional["Employee"]] = relationship()
    report_document: Mapped[Optional["HRDocument"]] = relationship()
