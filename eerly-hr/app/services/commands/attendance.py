from datetime import datetime, date, time
from uuid import UUID
from typing import Optional
from sqlalchemy.orm import Session
from app.database.models.auth import Employee
from app.database.models.hr import Attendance, Shift
from app.database.repositories import attendance_repo, employee_repo
from app.services.pipeline import execute_write_pipeline
from app.services.events.events import AttendanceMarked
from app.domain.entities.exceptions import BusinessRuleValidationException, DuplicateEntityException

class AttendanceCommandService:
    """Orchestrates Attendance write operations using the 11-step pipeline."""
    
    def mark_attendance(
        self,
        db: Session,
        actor: Employee,
        employee_id: UUID,
        attendance_date: date,
        clock_in: datetime,
        clock_out: Optional[datetime] = None
    ) -> Attendance:
        
        # 1. Input Validation
        def input_val():
            if not employee_id:
                raise BusinessRuleValidationException("Employee ID is required.")
            if not attendance_date:
                raise BusinessRuleValidationException("Attendance date is required.")
            if not clock_in:
                raise BusinessRuleValidationException("Clock-in timestamp is required.")
        
        # 2. Business Validation (Lateness & Overtime calculations)
        def business_val():
            if clock_out and clock_out <= clock_in:
                raise BusinessRuleValidationException("Clock-out must be after clock-in.")
            
            # Fetch employee to access their assigned shift
            emp = employee_repo.get_by_id(db, employee_id, actor.organization_id)
            if not emp:
                raise BusinessRuleValidationException("Employee record not found.")

        # 3. Duplicate Detection
        def duplicate_det():
            existing = attendance_repo.get_by_employee_and_date(
                db, employee_id, attendance_date, actor.organization_id
            )
            if existing and not clock_out:
                raise DuplicateEntityException(f"Attendance already marked for employee on {attendance_date}")

        # 8. Repository Transaction
        def repo_tx():
            existing = attendance_repo.get_by_employee_and_date(
                db, employee_id, attendance_date, actor.organization_id
            )
            
            # Determine status based on shift start time
            emp = employee_repo.get_by_id(db, employee_id, actor.organization_id)
            status = "Present"
            
            if emp and emp.shift:
                shift_start = emp.shift.start_time
                clock_in_time = clock_in.time()
                if clock_in_time > shift_start:
                    status = "Late"
            
            if existing:
                # Update existing clock out
                existing.clock_out = clock_out
                existing.status = status
                attendance_repo.save(db, existing)
                return existing
            else:
                # Create new entry
                attendance = Attendance(
                    organization_id=actor.organization_id,
                    employee_id=employee_id,
                    date=attendance_date,
                    clock_in=clock_in,
                    clock_out=clock_out,
                    status=status
                )
                attendance_repo.add(db, attendance)
                return attendance

        # 10. Domain Event
        def domain_event(result):
            return AttendanceMarked(attendance_id=result.id, employee_id=result.employee_id)

        # 11. Notification details
        def notif_msg(result):
            return f"Your attendance for {result.date} has been marked as {result.status}."

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=duplicate_det,
            permission_name="attendance:create",
            entitlement_name="attendance",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="MARK_ATTENDANCE",
            audit_entity_name="Attendance",
            domain_event_fn=domain_event,
            notification_title="Attendance Registered",
            notification_message_fn=notif_msg,
            notification_employee_id_fn=lambda result: result.employee_id
        )

attendance_command_service = AttendanceCommandService()
