from uuid import UUID
from typing import Optional
from sqlalchemy.orm import Session
from app.database.models.operation import Asset, Document, AuditLog, Notification
from app.database.repositories.base import BaseRepository

class AssetRepository(BaseRepository[Asset]):
    def __init__(self):
        super().__init__(Asset)

    def get_by_serial(self, db: Session, serial_number: str, organization_id: UUID) -> Optional[Asset]:
        """Fetches an asset by serial number, scoped by organization."""
        return db.query(Asset).filter(
            Asset.serial_number == serial_number,
            Asset.organization_id == organization_id,
            Asset.is_deleted == False
        ).first()


class DocumentRepository(BaseRepository[Document]):
    def __init__(self):
        super().__init__(Document)


class AuditLogRepository(BaseRepository[AuditLog]):
    def __init__(self):
        super().__init__(AuditLog)


class NotificationRepository(BaseRepository[Notification]):
    def __init__(self):
        super().__init__(Notification)
