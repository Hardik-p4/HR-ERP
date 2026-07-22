from sqlalchemy import Column, String, Numeric, Date, Text, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database.models.base import Base, BaseDBModel

class HRCompCycle(Base, BaseDBModel):
    __tablename__ = "hr_comp_cycles"

    cycle_name = Column(String(100), nullable=False)
    period = Column(String(50), nullable=False)  # e.g., 2026-H1, 2026-Annual
    status = Column(String(20), nullable=False, default="Planning")  # Planning, Open, Calibration, Closed
    effective_date = Column(Date, nullable=False)

    budget_pools = relationship("HRCompBudgetPool", back_populates="comp_cycle", cascade="all, delete-orphan")
    recommendations = relationship("HRMeritRecommendation", back_populates="comp_cycle", cascade="all, delete-orphan")


class HRCompBudgetPool(Base, BaseDBModel):
    __tablename__ = "hr_comp_budget_pools"

    comp_cycle_id = Column(UUID(as_uuid=True), ForeignKey("hr_comp_cycles.id"), nullable=False, index=True)
    scope_type = Column(String(20), nullable=False)  # Organization, Department, JobGrade
    scope_reference_id = Column(UUID(as_uuid=True), nullable=True)  # Dept ID, JobGrade ID, or null for Org
    total_budget_amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="USD")
    allocated_amount = Column(Numeric(12, 2), nullable=False, default=0.00)

    comp_cycle = relationship("HRCompCycle", back_populates="budget_pools")
    recommendations = relationship("HRMeritRecommendation", back_populates="budget_pool", cascade="all, delete-orphan")


class HRMeritRecommendation(Base, BaseDBModel):
    __tablename__ = "hr_merit_recommendations"

    comp_cycle_id = Column(UUID(as_uuid=True), ForeignKey("hr_comp_cycles.id"), nullable=False, index=True)
    budget_pool_id = Column(UUID(as_uuid=True), ForeignKey("hr_comp_budget_pools.id"), nullable=False, index=True)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True)
    position_id = Column(UUID(as_uuid=True), ForeignKey("hr_positions.id"), nullable=True, index=True)
    manager_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True)
    recommended_increase_amount = Column(Numeric(12, 2), nullable=False)
    recommended_increase_percentage = Column(Numeric(5, 2), nullable=True)
    linked_performance_rating = Column(Numeric(3, 2), nullable=True)
    status = Column(String(20), nullable=False, default="Draft")  # Draft, Submitted, Approved, Rejected
    justification = Column(Text, nullable=True)
    compensation_revision_id = Column(UUID(as_uuid=True), ForeignKey("hr_compensation_revisions.id"), nullable=True)

    comp_cycle = relationship("HRCompCycle", back_populates="recommendations")
    budget_pool = relationship("HRCompBudgetPool", back_populates="recommendations")
    employee = relationship("Employee", foreign_keys=[employee_id])
    position = relationship("HRPosition", foreign_keys=[position_id])
    manager = relationship("Employee", foreign_keys=[manager_id])
    compensation_revision = relationship("HRCompensationRevision", foreign_keys=[compensation_revision_id])


Index("idx_hr_comp_pool_cycle_scope", HRCompBudgetPool.organization_id, HRCompBudgetPool.comp_cycle_id, HRCompBudgetPool.scope_type)
Index("idx_hr_merit_rec_cycle_emp", HRMeritRecommendation.organization_id, HRMeritRecommendation.comp_cycle_id, HRMeritRecommendation.employee_id)
