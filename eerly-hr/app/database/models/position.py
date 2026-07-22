from sqlalchemy import Column, String, Integer, Date, Boolean, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database.models.base import Base, BaseDBModel

class HRPosition(Base, BaseDBModel):
    __tablename__ = "hr_positions"

    legal_entity_id = Column(UUID(as_uuid=True), ForeignKey("hr_legal_entities.id"), nullable=True)
    title = Column(String(100), nullable=False)
    department_id = Column(UUID(as_uuid=True), ForeignKey("departments.id"), nullable=False, index=True)
    job_grade_id = Column(UUID(as_uuid=True), ForeignKey("hr_job_grades.id"), nullable=True)
    reports_to_position_id = Column(UUID(as_uuid=True), ForeignKey("hr_positions.id"), nullable=True)
    cost_center = Column(String(50), nullable=False)
    budgeted_headcount = Column(Integer, nullable=False, default=1)
    status = Column(String(20), nullable=False, default="Open")  # Open, Filled, Frozen, Eliminated
    is_critical = Column(Boolean, nullable=False, default=False)

    department = relationship("Department", foreign_keys=[department_id])
    job_grade = relationship("HRJobGrade", foreign_keys=[job_grade_id])
    legal_entity = relationship("HRLegalEntity", foreign_keys=[legal_entity_id])
    reports_to_position = relationship("HRPosition", remote_side="HRPosition.id", foreign_keys=[reports_to_position_id])
    assignments = relationship("HRPositionAssignment", back_populates="position", cascade="all, delete-orphan")


class HRPositionAssignment(Base, BaseDBModel):
    __tablename__ = "hr_position_assignments"

    position_id = Column(UUID(as_uuid=True), ForeignKey("hr_positions.id"), nullable=False, index=True)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True)
    assigned_from = Column(Date, nullable=False)
    assigned_to = Column(Date, nullable=True)  # Null indicates current active assignment

    position = relationship("HRPosition", back_populates="assignments")
    employee = relationship("Employee", foreign_keys=[employee_id])


Index("idx_hr_position_dept_status", HRPosition.organization_id, HRPosition.department_id, HRPosition.status)
Index("idx_hr_pos_assignment_active", HRPositionAssignment.organization_id, HRPositionAssignment.position_id, HRPositionAssignment.assigned_to)
