from datetime import date, datetime, timezone
from uuid import UUID
from typing import Optional, List
from sqlalchemy import String, Date, DateTime, ForeignKey, Boolean, JSON, UniqueConstraint, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

class HRDocumentType(Base, BaseDBModel):
    __tablename__ = "hr_document_types"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    requires_acknowledgment: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_hr_doc_type_org_name"),
    )


class HRDocument(Base, BaseDBModel):
    __tablename__ = "hr_documents"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    document_type_id: Mapped[UUID] = mapped_column(ForeignKey("hr_document_types.id", ondelete="RESTRICT"), nullable=False, index=True)
    employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=True, index=True)
    confidentiality_tier: Mapped[str] = mapped_column(String(50), nullable=False, default="Internal")  # Public, Internal, Restricted
    current_version_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_document_versions.id", ondelete="SET NULL", use_alter=True, name="fk_current_version_id"), nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)

    # Relationships
    document_type: Mapped[HRDocumentType] = relationship()
    employee: Mapped[Optional["Employee"]] = relationship(back_populates="hr_documents", foreign_keys=[employee_id])
    versions: Mapped[List["HRDocumentVersion"]] = relationship(back_populates="document", foreign_keys="[HRDocumentVersion.document_id]", cascade="all, delete-orphan")
    current_version: Mapped[Optional["HRDocumentVersion"]] = relationship(foreign_keys=[current_version_id], post_update=True)


class HRDocumentVersion(Base, BaseDBModel):
    __tablename__ = "hr_document_versions"

    document_id: Mapped[UUID] = mapped_column(ForeignKey("hr_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1, 2, 3...
    storage_backend: Mapped[str] = mapped_column(String(50), nullable=False, default="local")
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    file_metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    uploaded_by: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_hr_doc_version_num"),
    )

    # Relationships
    document: Mapped[HRDocument] = relationship(back_populates="versions", foreign_keys=[document_id])
    uploader: Mapped[Optional["Employee"]] = relationship()


class HRDocumentExpiryAlert(Base, BaseDBModel):
    __tablename__ = "hr_document_expiry_alerts"

    document_id: Mapped[UUID] = mapped_column(ForeignKey("hr_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_date: Mapped[date] = mapped_column(Date, nullable=False)
    days_until_expiry: Mapped[int] = mapped_column(Integer, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("document_id", "days_until_expiry", name="uq_hr_doc_expiry_alert"),
    )

    # Relationships
    document: Mapped[HRDocument] = relationship()


class HRDocumentAcknowledgment(Base, BaseDBModel):
    __tablename__ = "hr_document_acknowledgments"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("hr_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("employee_id", "document_id", name="uq_hr_doc_ack_emp_doc"),
    )

    # Relationships
    employee: Mapped["Employee"] = relationship()
    document: Mapped[HRDocument] = relationship()


class HRDocumentAccessLog(Base, BaseDBModel):
    __tablename__ = "hr_document_access_logs"

    employee_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("hr_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    version_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("hr_document_versions.id", ondelete="SET NULL"), nullable=True)
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)  # view, download
    accessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    employee: Mapped[Optional["Employee"]] = relationship()
    document: Mapped[HRDocument] = relationship()
    version: Mapped[Optional[HRDocumentVersion]] = relationship()
