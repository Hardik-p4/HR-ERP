from datetime import date, datetime
from uuid import UUID
from typing import Optional, List
from sqlalchemy.orm import Session
from app.database.models.auth import Employee
from app.database.models.hr import Leave
from app.database.repositories import leave_repo, employee_repo
from app.services.pipeline import execute_write_pipeline
from app.services.events.events import LeaveRequested, LeaveApproved, LeaveRejected
from app.domain.entities.exceptions import BusinessRuleValidationException, EntityNotFoundException

class LeaveCommandService:
    """Orchestrates Leave workflows (Request, Approve, Reject) as a state machine."""
    
    def request_leave(
        self,
        db: Session,
        actor: Employee,
        employee_id: UUID,
        leave_type: str,
        start_date: date,
        end_date: date
    ) -> Leave:
        if not actor.organization_id:
            raise ValueError("Actor must belong to an organization")
        org_id = actor.organization_id

        # 1. Input Validation
        def input_val():
            if not employee_id:
                raise BusinessRuleValidationException("Employee ID is required.")
            if not leave_type:
                raise BusinessRuleValidationException("Leave type is required.")
            if not start_date or not end_date:
                raise BusinessRuleValidationException("Start and End dates are required.")
            if start_date < date.today():
                raise BusinessRuleValidationException("Leave start date cannot be in the past.")

        # 2. Business Validation (Leave date order and annual limit check)
        def business_val():
            if end_date < start_date:
                raise BusinessRuleValidationException("Leave end date must be after start date.")
            
            days_requested = (end_date - start_date).days + 1
            current_year = start_date.year
            
            # Compliance Pack Statutory Minimum checks
            from app.services.jurisdiction_resolver import jurisdiction_resolver
            resolved = jurisdiction_resolver.resolve_employee_jurisdiction(db, employee_id, start_date)
            leave_policy = resolved["leave_policies"].get(leave_type)
            if leave_policy:
                stat_min = leave_policy["statutory_minimum"]
                if days_requested < stat_min:
                    raise BusinessRuleValidationException(
                        f"Requested duration of {days_requested} days is less than the statutory minimum of {stat_min} days required for {leave_type} in {resolved['country_code']}."
                    )

            # Retrieve annual leave days already used
            used_days = leave_repo.get_annual_leave_days_used(db, employee_id, current_year, org_id)
            if used_days + days_requested > 20:  # Hard limit: 20 days per year
                raise BusinessRuleValidationException(
                    f"Leave balance exceeded. You have used {used_days}/20 days this year. Requested: {days_requested} days."
                )

        # 3. Duplicate Detection (Detect overlapping leave requests)
        def duplicate_det():
            existing = leave_repo.list_by_employee(db, employee_id, org_id)
            for leave in existing:
                if leave.status != "Rejected" and not leave.is_deleted:
                     # Check for date overlaps
                     if not (end_date < leave.start_date or start_date > leave.end_date):
                         raise BusinessRuleValidationException(
                             f"Overlapping leave request detected with existing leave ID {leave.id} ({leave.start_date} to {leave.end_date})"
                         )

        # 8. Repository Transaction
        def repo_tx():
            from app.database.models.admin_config import HRApprovalChainDefinition
            chain = db.query(HRApprovalChainDefinition).filter(
                HRApprovalChainDefinition.organization_id == org_id,
                HRApprovalChainDefinition.applicable_to == "Leave"
            ).first()

            pending_role = None
            if chain and chain.steps:
                pending_role = chain.steps[0]

            leave = Leave(
                organization_id=org_id,
                employee_id=employee_id,
                leave_type=leave_type,
                start_date=start_date,
                end_date=end_date,
                status="Pending",
                current_approval_step=0,
                pending_approver_role=pending_role
            )
            leave_repo.add(db, leave)
            return leave

        # 10. Domain Event
        def domain_event(result):
            return LeaveRequested(leave_id=result.id, employee_id=result.employee_id)

        # 11. Notification details
        def notif_msg(result):
            return f"Your request for {result.leave_type} leave from {result.start_date} to {result.end_date} has been submitted."

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=duplicate_det,
            permission_name="leave:create",
            entitlement_name="leaves",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="REQUEST_LEAVE",
            audit_entity_name="Leave",
            domain_event_fn=domain_event,
            notification_title="Leave Request Submitted",
            notification_message_fn=notif_msg,
            notification_employee_id_fn=lambda result: result.employee_id
        )

    def approve_leave(
        self,
        db: Session,
        actor: Employee,
        leave_id: UUID
    ) -> Leave:
        
        if not actor.organization_id:
            raise ValueError("Actor must belong to an organization")
        org_id = actor.organization_id

        # 1. Input Validation
        def input_val():
            if not leave_id:
                raise BusinessRuleValidationException("Leave ID is required.")

        # 2. Business Validation (Verify exists and is in Pending state)
        def business_val():
            leave = leave_repo.get_by_id(db, leave_id, org_id)
            if not leave:
                raise EntityNotFoundException("Leave", str(leave_id))
            if leave.status != "Pending":
                raise BusinessRuleValidationException(f"Cannot approve leave in status '{leave.status}'. Must be 'Pending'.")

            # Check approval chain
            from app.database.models.admin_config import HRApprovalChainDefinition
            chain = db.query(HRApprovalChainDefinition).filter(
                HRApprovalChainDefinition.organization_id == org_id,
                HRApprovalChainDefinition.applicable_to == "Leave"
            ).first()

            if chain and getattr(chain, "steps", None) and leave.pending_approver_role:
                required_role = leave.pending_approver_role
                actor_roles = [r.name for r in actor.roles]
                if required_role == "Manager":
                    manager_id = leave.employee.department.manager_id if (leave.employee.department and leave.employee.department.manager_id) else None
                    if actor.id != manager_id and "Manager" not in actor_roles and "Administrator" not in actor_roles:
                        raise BusinessRuleValidationException(
                            f"Current approval step requires manager approval. You are not authorized."
                        )
                else:
                    if required_role not in actor_roles and "Administrator" not in actor_roles:
                        raise BusinessRuleValidationException(
                            f"Current approval step requires '{required_role}' role. You have: {actor_roles}"
                        )

        # 8. Repository Transaction
        def repo_tx():
            leave = leave_repo.get_by_id(db, leave_id, org_id)
            if not leave:
                raise EntityNotFoundException("Leave", str(leave_id))
            from app.database.models.admin_config import HRApprovalChainDefinition
            chain = db.query(HRApprovalChainDefinition).filter(
                HRApprovalChainDefinition.organization_id == org_id,
                HRApprovalChainDefinition.applicable_to == "Leave"
            ).first()

            if chain and getattr(chain, "steps", None) and leave.pending_approver_role:
                steps = chain.steps
                next_step = leave.current_approval_step + 1
                if next_step < len(steps):
                    leave.current_approval_step = next_step
                    leave.pending_approver_role = steps[next_step]
                    leave.status = "Pending"
                else:
                    leave.current_approval_step = next_step
                    leave.pending_approver_role = None
                    leave.status = "Approved"
                    leave.approved_by = actor.id
            else:
                leave.status = "Approved"
                leave.approved_by = actor.id
                leave.pending_approver_role = None

            leave.touch(updated_by=actor.id)
            leave_repo.save(db, leave)
            return leave

        # 10. Domain Event
        def domain_event(result):
            return LeaveApproved(leave_id=result.id, employee_id=result.employee_id)

        # 11. Notification
        def notif_msg(result):
            return f"Your leave request from {result.start_date} to {result.end_date} has been approved."

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=lambda: None,
            permission_name="leave:approve",
            entitlement_name="leaves",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="APPROVE_LEAVE",
            audit_entity_name="Leave",
            domain_event_fn=domain_event,
            notification_title="Leave Request Approved",
            notification_message_fn=notif_msg,
            notification_employee_id_fn=lambda result: result.employee_id
        )

    def reject_leave(
        self,
        db: Session,
        actor: Employee,
        leave_id: UUID
    ) -> Leave:
        if not actor.organization_id:
            raise ValueError("Actor must belong to an organization")
        org_id = actor.organization_id

        # 1. Input Validation
        def input_val():
            if not leave_id:
                raise BusinessRuleValidationException("Leave ID is required.")

        # 2. Business Validation
        def business_val():
            leave = leave_repo.get_by_id(db, leave_id, org_id)
            if not leave:
                raise EntityNotFoundException("Leave", str(leave_id))
            if leave.status != "Pending":
                raise BusinessRuleValidationException(f"Cannot reject leave in status '{leave.status}'. Must be 'Pending'.")

        # 8. Repository Transaction
        def repo_tx():
            leave = leave_repo.get_by_id(db, leave_id, org_id)
            if not leave:
                raise EntityNotFoundException("Leave", str(leave_id))
            leave.status = "Rejected"
            leave.approved_by = actor.id
            leave.touch(updated_by=actor.id)
            leave_repo.save(db, leave)
            return leave

        # 10. Domain Event
        def domain_event(result):
            return LeaveRejected(leave_id=result.id, employee_id=result.employee_id)

        # 11. Notification
        def notif_msg(result):
            return f"Your leave request from {result.start_date} to {result.end_date} has been rejected."

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=lambda: None,
            permission_name="leave:approve",
            entitlement_name="leaves",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="REJECT_LEAVE",
            audit_entity_name="Leave",
            domain_event_fn=domain_event,
            notification_title="Leave Request Rejected",
            notification_message_fn=notif_msg,
            notification_employee_id_fn=lambda result: result.employee_id
        )

leave_command_service = LeaveCommandService()
