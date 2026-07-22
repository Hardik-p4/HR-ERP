from datetime import date, datetime
from uuid import UUID
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from sqlalchemy import String, Date, DateTime, ForeignKey, Numeric, Boolean, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

if TYPE_CHECKING:
    from app.database.models.auth import Employee
    from app.database.models.organization import Organization


class HRLegalEntity(Base, BaseDBModel):
    __tablename__ = "hr_legal_entities"

    entity_name: Mapped[str] = mapped_column(String(255), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    registered_address: Mapped[str] = mapped_column(String(500), nullable=False)
    statutory_ids: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    
    # Localization Configuration
    locale: Mapped[str] = mapped_column(String(20), nullable=False, default="en_IN")
    date_format: Mapped[str] = mapped_column(String(50), nullable=False, default="YYYY-MM-DD")
    number_format: Mapped[str] = mapped_column(String(50), nullable=False, default="en-IN")


class HREmployeeStatutoryID(Base, BaseDBModel):
    __tablename__ = "hr_employee_statutory_ids"

    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    id_type: Mapped[str] = mapped_column(String(50), nullable=False)  # PAN, UAN, Aadhaar, SSN, etc.
    id_value: Mapped[str] = mapped_column(String(500), nullable=False)  # Encrypted at rest

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", back_populates="employee_statutory_ids")


class HRCompliancePack(Base, BaseDBModel):
    __tablename__ = "hr_compliance_packs"

    pack_name: Mapped[str] = mapped_column(String(100), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False, default="1.0")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class HRPackStatutoryRule(Base, BaseDBModel):
    __tablename__ = "hr_pack_statutory_rules"

    pack_id: Mapped[UUID] = mapped_column(ForeignKey("hr_compliance_packs.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_type: Mapped[str] = mapped_column(String(100), nullable=False)  # PF, ESI, PT, TDS, Bonus, Gratuity, LWF, LabourCodes50Rule
    rule_definition: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class HRPackLeaveType(Base, BaseDBModel):
    __tablename__ = "hr_pack_leave_types"

    pack_id: Mapped[UUID] = mapped_column(ForeignKey("hr_compliance_packs.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_type_name: Mapped[str] = mapped_column(String(100), nullable=False)
    statutory_minimum: Mapped[int] = mapped_column(nullable=False, default=0)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class HRPackFilingTemplate(Base, BaseDBModel):
    __tablename__ = "hr_pack_filing_templates"

    pack_id: Mapped[UUID] = mapped_column(ForeignKey("hr_compliance_packs.id", ondelete="CASCADE"), nullable=False, index=True)
    filing_name: Mapped[str] = mapped_column(String(100), nullable=False)
    recurrence: Mapped[str] = mapped_column(String(50), nullable=False)  # Monthly, Quarterly, Annual
    format_reference: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
