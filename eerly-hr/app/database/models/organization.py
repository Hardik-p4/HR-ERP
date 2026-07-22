from datetime import date
from uuid import UUID
from typing import Optional, List
from sqlalchemy import String, Date, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.models.base import Base, BaseDBModel

class Organization(Base, BaseDBModel):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    subscription_plan: Mapped[str] = mapped_column(String(50), default="Starter", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    locations: Mapped[List["Location"]] = relationship(back_populates="organization", cascade="all, delete-orphan")
    holidays: Mapped[List["Holiday"]] = relationship(back_populates="organization", cascade="all, delete-orphan")
    departments: Mapped[List["Department"]] = relationship(back_populates="organization", cascade="all, delete-orphan")
    employees: Mapped[List["Employee"]] = relationship(back_populates="organization", cascade="all, delete-orphan", foreign_keys="[Employee.organization_id]")
    roles: Mapped[List["Role"]] = relationship(back_populates="organization", cascade="all, delete-orphan")
    permissions: Mapped[List["Permission"]] = relationship(back_populates="organization", cascade="all, delete-orphan")


class Location(Base, BaseDBModel):
    __tablename__ = "locations"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Relationships
    organization: Mapped["Organization"] = relationship(back_populates="locations")
    employees: Mapped[List["Employee"]] = relationship(back_populates="location")
    holidays: Mapped[List["Holiday"]] = relationship(back_populates="location", cascade="all, delete-orphan")


class Holiday(Base, BaseDBModel):
    __tablename__ = "holidays"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    location_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    organization: Mapped["Organization"] = relationship(back_populates="holidays")
    location: Mapped[Optional["Location"]] = relationship(back_populates="holidays")
