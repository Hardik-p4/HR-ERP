from uuid import UUID
from datetime import date
from typing import Optional, List
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database.models.hr import Department, Designation, Shift, Attendance, Leave
from app.database.repositories.base import BaseRepository

class DepartmentRepository(BaseRepository[Department]):
    def __init__(self):
        super().__init__(Department)

    def get_by_name(self, db: Session, name: str, organization_id: UUID) -> Optional[Department]:
        """Fetches a department by name, scoped by organization."""
        return db.query(Department).filter(
            Department.name == name,
            Department.organization_id == organization_id,
            Department.is_deleted == False
        ).first()


class DesignationRepository(BaseRepository[Designation]):
    def __init__(self):
        super().__init__(Designation)


class ShiftRepository(BaseRepository[Shift]):
    def __init__(self):
        super().__init__(Shift)


class AttendanceRepository(BaseRepository[Attendance]):
    def __init__(self):
        super().__init__(Attendance)

    def get_by_employee_and_date(self, db: Session, employee_id: UUID, attendance_date: date, organization_id: UUID) -> Optional[Attendance]:
        """Fetches attendance record for an employee on a specific date."""
        return db.query(Attendance).filter(
            Attendance.employee_id == employee_id,
            Attendance.date == attendance_date,
            Attendance.organization_id == organization_id,
            Attendance.is_deleted == False
        ).first()


class LeaveRepository(BaseRepository[Leave]):
    def __init__(self):
        super().__init__(Leave)

    def list_by_employee(self, db: Session, employee_id: UUID, organization_id: UUID) -> List[Leave]:
        """Lists all leaves for a specific employee."""
        return db.query(Leave).filter(
            Leave.employee_id == employee_id,
            Leave.organization_id == organization_id,
            Leave.is_deleted == False
        ).all()

    def get_annual_leave_days_used(self, db: Session, employee_id: UUID, year: int, organization_id: UUID) -> int:
        """Calculates total approved leave days taken by an employee in a given calendar year."""
        start_of_year = date(year, 1, 1)
        end_of_year = date(year, 12, 31)
        
        approved_leaves = db.query(Leave).filter(
            Leave.employee_id == employee_id,
            Leave.organization_id == organization_id,
            Leave.status == "Approved",
            Leave.start_date >= start_of_year,
            Leave.end_date <= end_of_year,
            Leave.is_deleted == False
        ).all()
        
        return sum((leave.end_date - leave.start_date).days + 1 for leave in approved_leaves)
