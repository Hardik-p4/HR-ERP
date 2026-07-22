from uuid import UUID
from typing import Optional
from sqlalchemy.orm import Session
from app.database.models.talent import Training, TrainingEnrollment, Performance
from app.database.repositories.base import BaseRepository

class TrainingRepository(BaseRepository[Training]):
    def __init__(self):
        super().__init__(Training)


class TrainingEnrollmentRepository(BaseRepository[TrainingEnrollment]):
    def __init__(self):
        super().__init__(TrainingEnrollment)

    def get_enrollment(self, db: Session, employee_id: UUID, training_id: UUID, organization_id: UUID) -> Optional[TrainingEnrollment]:
        """Fetches a specific training enrollment record, scoped by organization."""
        return db.query(TrainingEnrollment).filter(
            TrainingEnrollment.employee_id == employee_id,
            TrainingEnrollment.training_id == training_id,
            TrainingEnrollment.organization_id == organization_id,
            TrainingEnrollment.is_deleted == False
        ).first()


class PerformanceRepository(BaseRepository[Performance]):
    def __init__(self):
        super().__init__(Performance)
