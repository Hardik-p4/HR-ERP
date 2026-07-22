from datetime import datetime, timezone
from uuid import UUID, uuid4
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import DateTime, Integer, Boolean, ForeignKey
from typing import Optional

class Base(DeclarativeBase):
    """SQLAlchemy Declarative Base class."""
    pass

class BaseDBModel:
    """Base class for all application database models to ensure audit trails, 
    multi-tenancy scoping, and optimistic locking.
    """
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4, index=True)
    
    # organization_id is nullable because the Organization table itself or global system data might not have it
    organization_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE", use_alter=True, name="fk_org_id"),
        nullable=True, 
        index=True
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    created_by: Mapped[Optional[UUID]] = mapped_column(nullable=True)
    updated_by: Mapped[Optional[UUID]] = mapped_column(nullable=True)
    
    # Version column for optimistic locking
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    
    # Soft delete flag
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    def touch(self, updated_by: Optional[UUID] = None) -> None:
        """Updates the updated_at timestamp, increments version, and records modifier."""
        from datetime import datetime, timezone
        self.updated_at = datetime.now(timezone.utc)
        if updated_by is not None:
            self.updated_by = updated_by
        if self.version is None:
            self.version = 1
        else:
            self.version += 1

    def delete(self, deleted_by: Optional[UUID] = None) -> None:
        """Applies soft delete status to the entity."""
        self.is_deleted = True
        self.touch(updated_by=deleted_by)
