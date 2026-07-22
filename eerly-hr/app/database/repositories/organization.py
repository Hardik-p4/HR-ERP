from uuid import UUID
from typing import Optional
from sqlalchemy.orm import Session
from app.database.models.organization import Organization, Location
from app.database.repositories.base import BaseRepository

class OrganizationRepository(BaseRepository[Organization]):
    def __init__(self):
        super().__init__(Organization)

    def get_by_id(self, db: Session, id: UUID, organization_id: Optional[UUID] = None) -> Optional[Organization]:
        """Retrieves an organization. Scoping organization_id is ignored since it is the root model."""
        return db.query(Organization).filter(
            Organization.id == id,
            Organization.is_deleted == False
        ).first()


class LocationRepository(BaseRepository[Location]):
    def __init__(self):
        super().__init__(Location)
