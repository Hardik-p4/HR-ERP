from datetime import datetime, timezone
from uuid import UUID
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, ForeignKey, Boolean, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.organization import Organization

class HRCustomFieldDefinition(Base, BaseDBModel):
    __tablename__ = "hr_custom_field_definitions"

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g., "Employee"
    field_name: Mapped[str] = mapped_column(String(100), nullable=False)
    field_type: Mapped[str] = mapped_column(String(50), nullable=False)  # text, number, date, dropdown
    required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dropdown_options: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # List of strings for dropdown options

    __table_args__ = (
        UniqueConstraint("organization_id", "entity_type", "field_name", name="uq_custom_field_def_org_entity_name"),
    )


class HRCustomFieldValue(Base, BaseDBModel):
    __tablename__ = "hr_custom_field_values"

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    definition_id: Mapped[UUID] = mapped_column(ForeignKey("hr_custom_field_definitions.id", ondelete="CASCADE"), nullable=False, index=True)
    record_id: Mapped[UUID] = mapped_column(nullable=False, index=True)  # e.g., employee_id
    field_value: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    __table_args__ = (
        UniqueConstraint("organization_id", "definition_id", "record_id", name="uq_custom_field_val_org_def_record"),
    )

    # Relationships
    definition: Mapped[HRCustomFieldDefinition] = relationship()


class HRApprovalChainDefinition(Base, BaseDBModel):
    __tablename__ = "hr_approval_chain_definitions"

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    applicable_to: Mapped[str] = mapped_column(String(100), nullable=False)  # Leave, Expense, JobRequisition, CompensationRevision
    steps: Mapped[dict] = mapped_column(JSON, nullable=False)  # List of strings, e.g. ["Manager", "Administrator"]

    __table_args__ = (
        UniqueConstraint("organization_id", "applicable_to", name="uq_approval_chain_org_app"),
    )


class HRIntegrationConfig(Base, BaseDBModel):
    __tablename__ = "hr_integration_configs"

    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    integration_type: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. "BGV", "PayrollBank"
    config_values: Mapped[dict] = mapped_column(JSON, nullable=False)  # Dict/JSON config values
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "integration_type", name="uq_integration_config_org_type"),
    )
