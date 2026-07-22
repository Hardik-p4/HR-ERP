from uuid import UUID
from dataclasses import dataclass
from app.domain.entities.events import DomainEvent

@dataclass(frozen=True, kw_only=True)
class EmployeeCreated(DomainEvent):
    employee_id: UUID
    email: str


@dataclass(frozen=True, kw_only=True)
class EmployeeUpdated(DomainEvent):
    employee_id: UUID


@dataclass(frozen=True, kw_only=True)
class LeaveRequested(DomainEvent):
    leave_id: UUID
    employee_id: UUID


@dataclass(frozen=True, kw_only=True)
class LeaveApproved(DomainEvent):
    leave_id: UUID
    employee_id: UUID


@dataclass(frozen=True, kw_only=True)
class LeaveRejected(DomainEvent):
    leave_id: UUID
    employee_id: UUID


@dataclass(frozen=True, kw_only=True)
class AttendanceMarked(DomainEvent):
    attendance_id: UUID
    employee_id: UUID


@dataclass(frozen=True, kw_only=True)
class PayrollGenerated(DomainEvent):
    payroll_id: UUID
    employee_id: UUID


@dataclass(frozen=True, kw_only=True)
class AssetAssigned(DomainEvent):
    asset_id: UUID
    employee_id: UUID


@dataclass(frozen=True, kw_only=True)
class AssetReturned(DomainEvent):
    asset_id: UUID
    employee_id: UUID
