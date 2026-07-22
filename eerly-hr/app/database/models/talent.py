from datetime import date, datetime, timezone
from uuid import UUID
from typing import Optional, List, TYPE_CHECKING
from decimal import Decimal
from sqlalchemy import String, Date, DateTime, ForeignKey, Numeric, UniqueConstraint, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.talent_lifecycle_compliance import HRSkill

class Training(Base, BaseDBModel):
    __tablename__ = "trainings"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)

    # Relationships
    enrollments: Mapped[List["TrainingEnrollment"]] = relationship(back_populates="training", cascade="all, delete-orphan")


class TrainingEnrollment(Base, BaseDBModel):
    __tablename__ = "training_enrollments"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), primary_key=True)
    training_id: Mapped[UUID] = mapped_column(ForeignKey("trainings.id", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="Enrolled")  # Enrolled, Completed, Failed
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(back_populates="enrollments")
    training: Mapped[Training] = relationship(back_populates="enrollments")


class Performance(Base, BaseDBModel):
    __tablename__ = "performances"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    review_date: Mapped[date] = mapped_column(Date, nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False)  # e.g., 1.00 to 5.00 rating
    comments: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="Draft", nullable=False)
    review_instance_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_review_instances.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(back_populates="reviews", foreign_keys=[employee_id])
    reviewer: Mapped[Optional["Employee"]] = relationship(back_populates="given_reviews", foreign_keys=[reviewer_id])
    review_instance: Mapped[Optional["HRReviewInstance"]] = relationship(back_populates="legacy_performance", foreign_keys=[review_instance_id])


class HRReviewCycle(Base, BaseDBModel):
    __tablename__ = "hr_review_cycles"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Planned", nullable=False)  # Planned, Open, Closed
    triggered_by: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)  # system, manual

    # Relationships
    instances: Mapped[List["HRReviewInstance"]] = relationship(back_populates="review_cycle", cascade="all, delete-orphan")
    goals: Mapped[List["HRGoal"]] = relationship(back_populates="review_cycle")


class HRGoal(Base, BaseDBModel):
    __tablename__ = "hr_goals"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    review_cycle_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_review_cycles.id", ondelete="SET NULL"), nullable=True, index=True)
    parent_goal_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_goals.id", ondelete="SET NULL"), nullable=True, index=True)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    target_metric: Mapped[str] = mapped_column(String(500), nullable=False)
    weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(50), default="Draft", nullable=False)  # Draft, Active, Completed
    skill_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_skills.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    review_cycle: Mapped[Optional[HRReviewCycle]] = relationship(back_populates="goals")
    parent_goal: Mapped[Optional["HRGoal"]] = relationship(remote_side="[HRGoal.id]", back_populates="child_goals")
    child_goals: Mapped[List["HRGoal"]] = relationship(back_populates="parent_goal", cascade="all, delete-orphan")
    skill: Mapped[Optional["HRSkill"]] = relationship(foreign_keys=[skill_id])


class HRFeedbackEntry(Base, BaseDBModel):
    __tablename__ = "hr_feedback_entries"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    author_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    entry_type: Mapped[str] = mapped_column(String(50), nullable=False)  # Manager, Peer, Self
    content: Mapped[str] = mapped_column(String(2000), nullable=False)
    visibility_scope: Mapped[str] = mapped_column(String(50), default="Subject+Manager", nullable=False)  # Subject+Manager, ManagerOnly, Public

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    author: Mapped["Employee"] = relationship(foreign_keys=[author_employee_id])


class HRReviewInstance(Base, BaseDBModel):
    __tablename__ = "hr_review_instances"

    review_cycle_id: Mapped[UUID] = mapped_column(ForeignKey("hr_review_cycles.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False)  # Pending, In Progress, Calibrated, Finalized
    final_rating: Mapped[Optional[Decimal]] = mapped_column(Numeric(3, 2), nullable=True)

    # Relationships
    review_cycle: Mapped[HRReviewCycle] = relationship(back_populates="instances")
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    responses: Mapped[List["HRReviewResponse"]] = relationship(back_populates="review_instance", cascade="all, delete-orphan")
    adjustments: Mapped[List["HRCalibrationAdjustment"]] = relationship(back_populates="review_instance", cascade="all, delete-orphan")
    legacy_performance: Mapped[Optional["Performance"]] = relationship(back_populates="review_instance", cascade="all, delete-orphan", uselist=False, foreign_keys=[Performance.review_instance_id])


class HRReviewResponse(Base, BaseDBModel):
    __tablename__ = "hr_review_responses"

    review_instance_id: Mapped[UUID] = mapped_column(ForeignKey("hr_review_instances.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    reviewer_type: Mapped[str] = mapped_column(String(50), nullable=False)  # Self, Manager, Peer, Report
    ratings: Mapped[dict] = mapped_column(JSON, nullable=False)  # JSON ratings
    comments: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    review_instance: Mapped[HRReviewInstance] = relationship(back_populates="responses")
    reviewer: Mapped["Employee"] = relationship(foreign_keys=[reviewer_employee_id])


class HRCalibrationAdjustment(Base, BaseDBModel):
    __tablename__ = "hr_calibration_adjustments"

    review_instance_id: Mapped[UUID] = mapped_column(ForeignKey("hr_review_instances.id", ondelete="CASCADE"), nullable=False, index=True)
    pre_calibration_rating: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False)
    post_calibration_rating: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False)
    adjusted_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    justification: Mapped[str] = mapped_column(String(1000), nullable=False)
    adjusted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    review_instance: Mapped[HRReviewInstance] = relationship(back_populates="adjustments")
    adjuster: Mapped["Employee"] = relationship(foreign_keys=[adjusted_by])


class HRPIP(Base, BaseDBModel):
    __tablename__ = "hr_pips"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(2000), nullable=False)
    goals_to_address: Mapped[str] = mapped_column(String(2000), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    target_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    check_in_frequency: Mapped[str] = mapped_column(String(100), nullable=False)  # Weekly, Bi-weekly, Monthly
    outcome: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # Met, Unmet, Extended
    created_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    creator: Mapped["Employee"] = relationship(foreign_keys=[created_by])
    checkins: Mapped[List["HRPIPCheckin"]] = relationship(back_populates="pip", cascade="all, delete-orphan")


class HRPIPCheckin(Base, BaseDBModel):
    __tablename__ = "hr_pip_checkins"

    pip_id: Mapped[UUID] = mapped_column(ForeignKey("hr_pips.id", ondelete="CASCADE"), nullable=False, index=True)
    checkin_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str] = mapped_column(String(2000), nullable=False)
    conducted_by: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)

    # Relationships
    pip: Mapped[HRPIP] = relationship(back_populates="checkins")
    conductor: Mapped["Employee"] = relationship(foreign_keys=[conducted_by])
