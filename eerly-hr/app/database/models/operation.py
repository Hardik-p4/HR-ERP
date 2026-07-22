from datetime import date, datetime
from uuid import UUID
from typing import Optional
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

class Asset(Base, BaseDBModel):
    __tablename__ = "assets"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(100), nullable=False)
    assigned_to: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Unique constraint per organization
    __table_args__ = (
        UniqueConstraint("organization_id", "serial_number", name="uq_asset_org_serial"),
    )

    # Relationships
    assigned_employee: Mapped[Optional["Employee"]] = relationship(back_populates="assets")


class Document(Base, BaseDBModel):
    __tablename__ = "documents"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(100), nullable=False)
    employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=True, index=True)

    # Relationships
    employee: Mapped[Optional["Employee"]] = relationship(back_populates="documents")


class AuditLog(Base, BaseDBModel):
    __tablename__ = "audit_logs"

    actor_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False, default="user")
    action: Mapped[str] = mapped_column(String(100), nullable=False)  # CREATE_EMPLOYEE, UPDATE_SHIFT, etc.
    entity_name: Mapped[str] = mapped_column(String(100), nullable=False)  # Employee, Shift, etc.
    entity_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    old_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)

    # Relationships
    actor: Mapped[Optional["Employee"]] = relationship()


class Notification(Base, BaseDBModel):
    __tablename__ = "notifications"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(String(1000), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    employee: Mapped["Employee"] = relationship(back_populates="notifications")
