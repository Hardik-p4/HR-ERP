from datetime import datetime
from typing import Optional, List, TYPE_CHECKING
from uuid import UUID
from sqlalchemy import Column, String, DateTime, Text, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.position import HRPosition
    from app.database.models.auth import Employee


class HRSuccessionPool(Base, BaseDBModel):
    __tablename__ = "hr_succession_pools"

    position_id = Column(PG_UUID(as_uuid=True), ForeignKey("hr_positions.id", ondelete="CASCADE"), nullable=False, index=True)
    last_reviewed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("organization_id", "position_id", name="uq_succession_pool_org_pos"),
    )

    position = relationship("HRPosition", foreign_keys=[position_id])
    candidates = relationship("HRSuccessorCandidate", back_populates="pool", cascade="all, delete-orphan")
    reviews = relationship("HRSuccessionReview", back_populates="pool", cascade="all, delete-orphan")


class HRSuccessorCandidate(Base, BaseDBModel):
    __tablename__ = "hr_successor_candidates"

    pool_id = Column(PG_UUID(as_uuid=True), ForeignKey("hr_succession_pools.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id = Column(PG_UUID(as_uuid=True), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    readiness_rating = Column(String(50), nullable=False)  # Ready Now, Ready in 1-2 Years, Ready in 3+ Years, Not Ready
    potential_rating = Column(String(50), nullable=False)  # Low, Medium, High
    rationale_notes = Column(Text, nullable=True)
    development_plan_type = Column(String(50), nullable=True)  # Goal, Training
    development_plan_reference_id = Column(PG_UUID(as_uuid=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("pool_id", "employee_id", name="uq_successor_candidate_pool_emp"),
    )

    pool = relationship("HRSuccessionPool", back_populates="candidates")
    employee = relationship("Employee", foreign_keys=[employee_id])


class HRSuccessionReview(Base, BaseDBModel):
    __tablename__ = "hr_succession_reviews"

    pool_id = Column(PG_UUID(as_uuid=True), ForeignKey("hr_succession_pools.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewed_by = Column(PG_UUID(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    changes_summary = Column(Text, nullable=False)

    pool = relationship("HRSuccessionPool", back_populates="reviews")
    reviewer = relationship("Employee", foreign_keys=[reviewed_by])
