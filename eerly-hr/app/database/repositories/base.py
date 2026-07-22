from uuid import UUID
from typing import TypeVar, Type, Generic, List, Optional
from sqlalchemy.orm import Session
from app.database.models.base import Base

ModelType = TypeVar("ModelType", bound=Base)

class BaseRepository(Generic[ModelType]):
    """Generic repository providing base CRUD operations for database models.
    Enforces soft-delete filtering and multi-tenant scoping.
    """
    def __init__(self, model: Type[ModelType]):
        self.model = model

    def add(self, db: Session, obj: ModelType) -> None:
        """Adds a new object to the database session."""
        db.add(obj)

    def get_by_id(self, db: Session, id: UUID, organization_id: UUID) -> Optional[ModelType]:
        """Retrieves a single record by ID, scoped to the organization and excluding deleted items."""
        return db.query(self.model).filter(
            self.model.id == id,
            self.model.organization_id == organization_id,
            self.model.is_deleted == False
        ).first()

    def list(self, db: Session, organization_id: UUID, page: int = 1, limit: int = 20) -> List[ModelType]:
        """Lists records, applying pagination, organization scoping, and soft-delete filtering."""
        return db.query(self.model).filter(
            self.model.organization_id == organization_id,
            self.model.is_deleted == False
        ).offset((page - 1) * limit).limit(limit).all()

    def save(self, db: Session, obj: ModelType) -> None:
        """Flushes session modifications. Transaction commits are handled by UnitOfWork/Pipeline."""
        db.flush()
