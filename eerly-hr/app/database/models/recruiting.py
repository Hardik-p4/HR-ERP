from datetime import date, datetime, timezone
from uuid import UUID
from typing import Optional, List
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, UniqueConstraint, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel
from app.database.models.position import HRPosition

class HRJobRequisition(Base, BaseDBModel):
    __tablename__ = "hr_job_requisitions"

    requested_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    department_id: Mapped[UUID] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    designation_id: Mapped[UUID] = mapped_column(ForeignKey("designations.id", ondelete="RESTRICT"), nullable=False, index=True)
    grade: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    justification: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, Approved, Rejected

    job_grade_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_job_grades.id", ondelete="SET NULL"), nullable=True, index=True)
    job_family_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_job_families.id", ondelete="SET NULL"), nullable=True, index=True)
    position_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_positions.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    requester: Mapped["Employee"] = relationship(foreign_keys=[requested_by])
    department: Mapped["Department"] = relationship()
    designation: Mapped["Designation"] = relationship()
    job_grade: Mapped[Optional["HRJobGrade"]] = relationship()
    job_family: Mapped[Optional["HRJobFamily"]] = relationship()
    position: Mapped[Optional[HRPosition]] = relationship("HRPosition", foreign_keys=[position_id])


class HRJobPosting(Base, BaseDBModel):
    __tablename__ = "hr_job_postings"

    requisition_id: Mapped[UUID] = mapped_column(ForeignKey("hr_job_requisitions.id", ondelete="RESTRICT"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(4000), nullable=False)
    department_id: Mapped[UUID] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Open", nullable=False)  # Open, Closed, On Hold
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    job_grade_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_job_grades.id", ondelete="SET NULL"), nullable=True, index=True)
    job_family_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_job_families.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    requisition: Mapped[HRJobRequisition] = relationship()
    department: Mapped["Department"] = relationship()
    job_grade: Mapped[Optional["HRJobGrade"]] = relationship()
    job_family: Mapped[Optional["HRJobFamily"]] = relationship()


class HRPipelineStage(Base, BaseDBModel):
    __tablename__ = "hr_pipeline_stages"

    stage_name: Mapped[str] = mapped_column(String(100), nullable=False)
    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "stage_name", name="uq_hr_pipeline_stage_org_name"),
    )


class HRCandidate(Base, BaseDBModel):
    __tablename__ = "hr_candidates"

    job_posting_id: Mapped[UUID] = mapped_column(ForeignKey("hr_job_postings.id", ondelete="RESTRICT"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    current_stage_id: Mapped[UUID] = mapped_column(ForeignKey("hr_pipeline_stages.id", ondelete="RESTRICT"), nullable=False, index=True)
    referrer_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    resume_document_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_documents.id", ondelete="SET NULL"), nullable=True, index=True)
    bgv_status: Mapped[str] = mapped_column(String(50), default="Not Started", nullable=False)  # Not Started, In Progress, Cleared, Flagged
    referral_bonus_status: Mapped[str] = mapped_column(String(50), default="Not Eligible", nullable=False)  # Not Eligible, Pending, Approved, Paid, Disqualified

    bgv_vendor_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    bgv_check_types: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    work_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    legal_entity_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_legal_entities.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    job_posting: Mapped[HRJobPosting] = relationship()
    current_stage: Mapped[HRPipelineStage] = relationship()
    referrer: Mapped[Optional["Employee"]] = relationship(foreign_keys=[referrer_id])
    resume_document: Mapped[Optional["HRDocument"]] = relationship()
    legal_entity: Mapped[Optional["HRLegalEntity"]] = relationship()


class HRCandidateStageHistory(Base, BaseDBModel):
    __tablename__ = "hr_candidate_stage_history"

    candidate_id: Mapped[UUID] = mapped_column(ForeignKey("hr_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_id: Mapped[UUID] = mapped_column(ForeignKey("hr_pipeline_stages.id", ondelete="RESTRICT"), nullable=False, index=True)
    entered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    moved_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False)

    # Relationships
    candidate: Mapped[HRCandidate] = relationship()
    stage: Mapped[HRPipelineStage] = relationship()
    mover: Mapped["Employee"] = relationship(foreign_keys=[moved_by])


class HRInterview(Base, BaseDBModel):
    __tablename__ = "hr_interviews"

    candidate_id: Mapped[UUID] = mapped_column(ForeignKey("hr_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    job_posting_id: Mapped[UUID] = mapped_column(ForeignKey("hr_job_postings.id", ondelete="RESTRICT"), nullable=False, index=True)
    interviewer_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Scheduled", nullable=False)  # Scheduled, Completed, Cancelled

    # Relationships
    candidate: Mapped[HRCandidate] = relationship()
    job_posting: Mapped[HRJobPosting] = relationship()
    interviewer: Mapped["Employee"] = relationship(foreign_keys=[interviewer_employee_id])


class HRInterviewScorecard(Base, BaseDBModel):
    __tablename__ = "hr_interview_scorecards"

    interview_id: Mapped[UUID] = mapped_column(ForeignKey("hr_interviews.id", ondelete="CASCADE"), nullable=False, index=True)
    interviewer_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    ratings: Mapped[dict] = mapped_column(JSON, nullable=False)
    overall_recommendation: Mapped[str] = mapped_column(String(50), nullable=False)  # Hire, No Hire, Strong Hire, Strong No Hire
    notes: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)

    # Relationships
    interview: Mapped[HRInterview] = relationship()
    interviewer: Mapped["Employee"] = relationship(foreign_keys=[interviewer_employee_id])


class HROffer(Base, BaseDBModel):
    __tablename__ = "hr_offers"

    candidate_id: Mapped[UUID] = mapped_column(ForeignKey("hr_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    proposed_salary_structure_id: Mapped[UUID] = mapped_column(ForeignKey("hr_salary_structures.id", ondelete="RESTRICT"), nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Draft", nullable=False)  # Draft, Sent, Accepted, Declined, Expired
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    candidate: Mapped[HRCandidate] = relationship()
    proposed_salary_structure: Mapped["HRSalaryStructure"] = relationship()
