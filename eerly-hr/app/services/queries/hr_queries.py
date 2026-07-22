from uuid import UUID
from datetime import date, timedelta
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from app.database.models.auth import Employee
from app.database.models.hr import Attendance, Leave
from app.database.models.operation import Asset
from app.database.repositories import (
    attendance_repo,
    leave_repo,
    asset_repo,
    employee_repo
)

class AttendanceQueryService:
    def get_unreconciled_attendance(self, db: Session, target_date: date, organization_id: UUID) -> List[Attendance]:
        """Queries attendance records for a target date that lack a clock_out timestamp."""
        return db.query(Attendance).filter(
            Attendance.date == target_date,
            Attendance.clock_out == None,
            Attendance.organization_id == organization_id,
            Attendance.is_deleted == False
        ).all()


class LeaveQueryService:
    def get_pending_leaves(self, db: Session, organization_id: UUID) -> List[Leave]:
        """Queries all leave requests currently in 'Pending' status."""
        return db.query(Leave).filter(
            Leave.status == "Pending",
            Leave.organization_id == organization_id,
            Leave.is_deleted == False
        ).all()


class AssetQueryService:
    def get_return_due_assets(self, db: Session, threshold_date: date, organization_id: UUID) -> List[Asset]:
        """Queries all assets assigned before a threshold date (e.g. 30 days ago) that are due for check-in."""
        return db.query(Asset).filter(
            Asset.assigned_to != None,
            Asset.assigned_date <= threshold_date,
            Asset.organization_id == organization_id,
            Asset.is_deleted == False
        ).all()


class EmployeeQueryService:
    def get_all_active_employees(self, db: Session, organization_id: UUID) -> List[Employee]:
        """Queries all active employee records for an organization."""
        return db.query(Employee).filter(
            Employee.is_active == True,
            Employee.organization_id == organization_id,
            Employee.is_deleted == False
        ).all()


attendance_query_service = AttendanceQueryService()
leave_query_service = LeaveQueryService()
asset_query_service = AssetQueryService()
employee_query_service = EmployeeQueryService()
