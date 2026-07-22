from uuid import UUID
from typing import Optional
from sqlalchemy.orm import Session
from app.database.models.auth import Employee
from app.database.repositories import (
    employee_repo, 
    department_repo, 
    designation_repo, 
    location_repo, 
    shift_repo
)
from app.services.pipeline import execute_write_pipeline
from app.services.events.events import EmployeeCreated
from app.domain.entities.exceptions import BusinessRuleValidationException, DuplicateEntityException, EntityNotFoundException

class EmployeeCommandService:
    """Orchestrates Employee write operations and cross-table references checks."""
    
    def create_employee(
        self,
        db: Session,
        actor: Employee,
        email: str,
        password_hash: str,
        first_name: str,
        last_name: str,
        department_id: Optional[UUID] = None,
        designation_id: Optional[UUID] = None,
        location_id: Optional[UUID] = None,
        shift_id: Optional[UUID] = None
    ) -> Employee:
        
        # 1. Input Validation
        def input_val():
            if not email:
                raise BusinessRuleValidationException("Email is required.")
            if not password_hash:
                raise BusinessRuleValidationException("Password hash is required.")
            if not first_name or not last_name:
                raise BusinessRuleValidationException("First and last names are required.")

        # 2. Business Validation (Cross-Table validation)
        def business_val():
            if department_id:
                dept = department_repo.get_by_id(db, department_id, actor.organization_id)
                if not dept:
                    raise EntityNotFoundException("Department", str(department_id))
            if designation_id:
                desig = designation_repo.get_by_id(db, designation_id, actor.organization_id)
                if not desig:
                    raise EntityNotFoundException("Designation", str(designation_id))
            if location_id:
                loc = location_repo.get_by_id(db, location_id, actor.organization_id)
                if not loc:
                    raise EntityNotFoundException("Location", str(location_id))
            if shift_id:
                shift = shift_repo.get_by_id(db, shift_id, actor.organization_id)
                if not shift:
                    raise EntityNotFoundException("Shift", str(shift_id))

        # 3. Duplicate Detection
        def duplicate_det():
            existing = employee_repo.get_by_email(db, email, actor.organization_id)
            if existing:
                raise DuplicateEntityException(f"Employee with email '{email}' already exists.")

        # 8. Repository Transaction
        def repo_tx():
            emp = Employee(
                organization_id=actor.organization_id,
                email=email,
                password_hash=password_hash,
                first_name=first_name,
                last_name=last_name,
                department_id=department_id,
                designation_id=designation_id,
                location_id=location_id,
                shift_id=shift_id
            )
            employee_repo.add(db, emp)
            return emp

        # 10. Domain Event
        def domain_event(result):
            return EmployeeCreated(employee_id=result.id, email=result.email)

        # 11. Notification
        def notif_msg(result):
            return f"Welcome {result.first_name}! Your employee account has been created."

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=duplicate_det,
            permission_name="employee:create",
            entitlement_name="basic_hr",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="CREATE_EMPLOYEE",
            audit_entity_name="Employee",
            domain_event_fn=domain_event,
            notification_title="Account Created",
            notification_message_fn=notif_msg,
            notification_employee_id_fn=lambda result: result.id
        )

employee_command_service = EmployeeCommandService()
