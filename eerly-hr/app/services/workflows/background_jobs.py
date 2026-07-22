from uuid import UUID
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import logging
from sqlalchemy.orm import Session
from app.database.models.auth import Employee
from app.database.models.talent import Performance
from app.services.queries.hr_queries import (
    attendance_query_service,
    leave_query_service,
    asset_query_service,
    employee_query_service
)
from app.services.commands.attendance import attendance_command_service
from app.services.commands.leave import leave_command_service
from app.services.commands.asset import asset_command_service
from app.database.models.operation import Notification
from app.security.audit.service import create_audit_entry, ZERO_ACTOR_ID

from typing import Optional

logger = logging.getLogger(__name__)

class BackgroundWorkflows:
    """Business workflow orchestrator for system maintenance and scheduler tasks.
    Only interacts with Query Services and Command Services.
    """

    def reconcile_attendance(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Daily Attendance Reconciliation:
        Identifies yesterday's clock-ins lacking a clock-out. Automatically clocks them out 
        and marks them as Anomaly.
        """
        if not actor:
            from app.integrations.tasks import get_system_actor
            actor = get_system_actor()
            
        yesterday = date.today() - timedelta(days=1)
        anomalies = attendance_query_service.get_unreconciled_attendance(db, yesterday, organization_id)
        
        count = 0
        for attendance in anomalies:
            # Force auto-clock-out at standard end time (e.g. 8 hours after clock-in)
            auto_clock_out = attendance.clock_in + timedelta(hours=8)
            attendance_command_service.mark_attendance(
                db=db,
                actor=actor,
                employee_id=attendance.employee_id,
                attendance_date=yesterday,
                clock_in=attendance.clock_in,
                clock_out=auto_clock_out
            )
            # Update status to Anomaly
            attendance.status = "Anomaly"
            db.commit()
            count += 1
            
        return count

    def accrue_leave_balances(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Periodic Leave balance accrual simulation. 
        Logs audit events for organization-wide updates.
        """
        active_employees = employee_query_service.get_all_active_employees(db, organization_id)
        
        # Log audit at the start of accrual run
        create_audit_entry(
            db=db,
            organization_id=organization_id,
            actor_id=actor.id if actor else None,
            actor_type="system" if (not actor or actor.id == ZERO_ACTOR_ID) else "user",
            action="ACCRUE_LEAVE_BALANCES_START",
            entity_name="LeaveAccrualPolicy",
            entity_id=organization_id,
            new_values={"employee_count": len(active_employees)},
        )
        
        # Simulate balance increment notifications
        for emp in active_employees:
            notification = Notification(
                organization_id=organization_id,
                employee_id=emp.id,
                title="Leave Balance Accrued",
                message="Your annual leave balance has been refreshed and credited with 2 days."
            )
            db.add(notification)
            
        db.commit()
        return len(active_employees)

    def send_leave_reminders(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Leave approval reminders:
        Scans for 'Pending' leaves and triggers reminder alerts for managers.
        """
        pending_leaves = leave_query_service.get_pending_leaves(db, organization_id)
        
        count = 0
        for leave in pending_leaves:
            # If the employee belongs to a department with a manager, alert the manager
            if leave.employee.department and leave.employee.department.manager_id:
                manager_id = leave.employee.department.manager_id
                notification = Notification(
                    organization_id=organization_id,
                    employee_id=manager_id,
                    title="Leave Approval Reminder",
                    message=f"Leave request for {leave.employee.first_name} {leave.employee.last_name} ({leave.start_date} to {leave.end_date}) is pending your approval."
                )
                db.add(notification)
                count += 1
                
        db.commit()
        return count

    def check_asset_expiries(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Asset return reminders:
        Notifies employees holding assets past standard check-out timelines (e.g. assigned > 30 days ago).
        """
        threshold_date = date.today() - timedelta(days=30)
        due_assets = asset_query_service.get_return_due_assets(db, threshold_date, organization_id)
        
        count = 0
        for asset in due_assets:
            if asset.assigned_to:
                notification = Notification(
                    organization_id=organization_id,
                    employee_id=asset.assigned_to,
                    title="Asset Return Reminder",
                    message=f"Reminder: Asset '{asset.name}' (S/N: {asset.serial_number}) assigned to you on {asset.assigned_date} is due for return."
                )
                db.add(notification)
                count += 1
                
        db.commit()
        return count

    def trigger_performance_cycle(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Triggers a new performance review cycle:
        Creates an HRReviewCycle and HRReviewInstance for all active employees.
        Also syncs a legacy Performance review record in Draft.
        """
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.talent import HRReviewCycle, HRReviewInstance, Performance
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]
            
        count = 0
        for org_id in org_ids:
            cycle_name = f"Review Cycle - {date.today().strftime('%Y-%m-%d')}"
            cycle = HRReviewCycle(
                organization_id=org_id,
                name=cycle_name,
                period_start=date.today(),
                period_end=date.today() + timedelta(days=30),
                status="Open",
                triggered_by="system"
            )
            db.add(cycle)
            db.flush()
            
            active_employees = employee_query_service.get_all_active_employees(db, org_id)
            for emp in active_employees:
                inst = HRReviewInstance(
                    organization_id=org_id,
                    review_cycle_id=cycle.id,
                    employee_id=emp.id,
                    status="Pending"
                )
                db.add(inst)
                db.flush()
                
                # Create legacy Performance review in Draft
                review = Performance(
                    organization_id=org_id,
                    employee_id=emp.id,
                    reviewer_id=actor.id if actor else None,
                    review_date=date.today(),
                    score=Decimal("0.00"),
                    comments="Draft review initialized by system.",
                    status="Draft",
                    review_instance_id=inst.id
                )
                db.add(review)
                
                notification = Notification(
                    organization_id=org_id,
                    employee_id=emp.id,
                    title="Performance Cycle Triggered",
                    message=f"A new performance review cycle '{cycle_name}' has been opened. Please fill out your self-assessment."
                )
                db.add(notification)
                count += 1
                
        db.commit()
        return count

    def review_response_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Scans for open review cycles and alerts employees and managers with outstanding submissions."""
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.talent import HRReviewCycle, HRReviewInstance, HRReviewResponse
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]
            
        count = 0
        for org_id in org_ids:
            open_cycles = db.query(HRReviewCycle).filter(
                HRReviewCycle.organization_id == org_id,
                HRReviewCycle.status == "Open",
                HRReviewCycle.is_deleted == False
            ).all()
            
            for cycle in open_cycles:
                instances = db.query(HRReviewInstance).filter(
                    HRReviewInstance.review_cycle_id == cycle.id,
                    HRReviewInstance.status.in_(["Pending", "In Progress"]),
                    HRReviewInstance.is_deleted == False
                ).all()
                
                for inst in instances:
                    submitted_reviewer_ids = {r.reviewer_employee_id for r in inst.responses if not r.is_deleted}
                    
                    # 1. Check self review
                    if inst.employee_id not in submitted_reviewer_ids:
                        notification = Notification(
                            organization_id=org_id,
                            employee_id=inst.employee_id,
                            title="Review Submission Reminder",
                            message=f"Reminder: Please submit your self-assessment for the review cycle '{cycle.name}'."
                        )
                        db.add(notification)
                        count += 1
                        
                    # 2. Check manager review
                    manager_id = inst.employee.department.manager_id if inst.employee.department else None
                    if manager_id and manager_id not in submitted_reviewer_ids:
                        notification = Notification(
                            organization_id=org_id,
                            employee_id=manager_id,
                            title="Review Submission Reminder",
                            message=f"Reminder: Please submit your manager review for {inst.employee.first_name} {inst.employee.last_name} in cycle '{cycle.name}'."
                        )
                        db.add(notification)
                        count += 1
                        
        db.commit()
        return count

    def return_to_work_checkin_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Scans active return-to-work plans and alerts Health & Safety Officers when a check-in date has arrived.
        Generic notification text is used to prevent leaking medical specifics.
        """
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.health_safety import HRReturnToWorkPlan
        from app.database.models.auth import Role, employee_roles
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]
            
        count = 0
        today_str = date.today().isoformat()
        
        for org_id in org_ids:
            # Find Health & Safety Officers in this org
            hs_role = db.query(Role).filter(
                Role.name == "Health & Safety Officer",
                Role.organization_id == org_id,
                Role.is_deleted == False
            ).first()
            
            if not hs_role:
                continue
                
            hs_officers = db.query(Employee).join(
                employee_roles, Employee.id == employee_roles.c.employee_id
            ).filter(
                employee_roles.c.role_id == hs_role.id,
                Employee.organization_id == org_id,
                Employee.is_deleted == False
            ).all()
            
            if not hs_officers:
                continue
                
            # Scan active return-to-work plans
            plans = db.query(HRReturnToWorkPlan).filter(
                HRReturnToWorkPlan.organization_id == org_id,
                HRReturnToWorkPlan.is_deleted == False
            ).all()
            
            for plan in plans:
                schedule = plan.schedule or []
                # Find current stage's check-in date
                current_stage_data = next((s for s in schedule if s.get("stage") == plan.current_stage), None)
                if not current_stage_data:
                    continue
                    
                checkin_date_str = current_stage_data.get("checkin_date")
                if not checkin_date_str:
                    continue
                    
                # If checkin date has arrived (or is today/past)
                if checkin_date_str <= today_str:
                    # Notify all Health & Safety Officers
                    for officer in hs_officers:
                        # Check if a duplicate notification was already sent today for this plan
                        existing = db.query(Notification).filter(
                            Notification.organization_id == org_id,
                            Notification.employee_id == officer.id,
                            Notification.title == "Return to Work Check-in Due",
                            Notification.created_at >= datetime.combine(date.today(), datetime.min.time(), tzinfo=timezone.utc),
                            Notification.is_deleted == False
                        ).first()
                        
                        if not existing:
                            notification = Notification(
                                organization_id=org_id,
                                employee_id=officer.id,
                                title="Return to Work Check-in Due",
                                message="A return-to-work check-in is due for a rehabilitation plan."
                            )
                            db.add(notification)
                            count += 1
                            
        db.commit()
        return count

    def compliance_obligation_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Scans upcoming compliance deadlines within 7 days and alerts Administrators and Ethics/Compliance Officers."""
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.employee_relations import HRComplianceObligation
        from app.database.models.auth import Role, employee_roles
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]
            
        count = 0
        today = date.today()
        threshold = today + timedelta(days=7)
        
        for org_id in org_ids:
            # Find admin & compliance officer roles
            roles = db.query(Role).filter(
                Role.name.in_(["Administrator", "Ethics/Compliance Officer"]),
                Role.organization_id == org_id,
                Role.is_deleted == False
            ).all()
            
            if not roles:
                continue
                
            role_ids = [r.id for r in roles]
            recipients = db.query(Employee).join(
                employee_roles, Employee.id == employee_roles.c.employee_id
            ).filter(
                employee_roles.c.role_id.in_(role_ids),
                Employee.organization_id == org_id,
                Employee.is_deleted == False
            ).all()
            
            if not recipients:
                continue
                
            obligations = db.query(HRComplianceObligation).filter(
                HRComplianceObligation.organization_id == org_id,
                HRComplianceObligation.next_due_date >= today,
                HRComplianceObligation.next_due_date <= threshold,
                HRComplianceObligation.is_deleted == False
            ).all()
            
            for obl in obligations:
                for recip in recipients:
                    # Check if a duplicate notification was already sent today for this obligation
                    existing = db.query(Notification).filter(
                        Notification.organization_id == org_id,
                        Notification.employee_id == recip.id,
                        Notification.title == "Upcoming Compliance Deadline",
                        Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                        Notification.is_deleted == False
                    ).first()
                    
                    if not existing:
                        notification = Notification(
                            organization_id=org_id,
                            employee_id=recip.id,
                            title="Upcoming Compliance Deadline",
                            message=f"Compliance obligation '{obl.obligation_name}' is due on {obl.next_due_date.isoformat()}."
                        )
                        db.add(notification)
                        count += 1
                        
        db.commit()
        return count

    def work_authorization_expiry_check_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Scans upcoming work-authorization expiries within 30 days and alerts the subject employee and HR/Admins."""
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.employee_relations import HRWorkAuthorizationRecord
        from app.database.models.auth import Role, employee_roles
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]
            
        count = 0
        today = date.today()
        threshold = today + timedelta(days=30)
        
        for org_id in org_ids:
            # Find Admin & Compliance roles
            roles = db.query(Role).filter(
                Role.name.in_(["Administrator", "Ethics/Compliance Officer"]),
                Role.organization_id == org_id,
                Role.is_deleted == False
            ).all()
            
            role_ids = [r.id for r in roles] if roles else []
            compliance_officers = db.query(Employee).join(
                employee_roles, Employee.id == employee_roles.c.employee_id
            ).filter(
                employee_roles.c.role_id.in_(role_ids),
                Employee.organization_id == org_id,
                Employee.is_deleted == False
            ).all() if role_ids else []
            
            records = db.query(HRWorkAuthorizationRecord).filter(
                HRWorkAuthorizationRecord.organization_id == org_id,
                HRWorkAuthorizationRecord.expiry_date != None,
                HRWorkAuthorizationRecord.expiry_date >= today,
                HRWorkAuthorizationRecord.expiry_date <= threshold,
                HRWorkAuthorizationRecord.is_deleted == False
            ).all()
            
            for rec in records:
                # Notify the subject employee themselves
                recipients = [rec.employee] if rec.employee is not None else []
                # Also notify compliance officers / admins
                recipients.extend(compliance_officers)
                
                # Deduplicate recipients
                recipient_ids = {r.id for r in recipients if r is not None}
                
                for r_id in recipient_ids:
                    # Check duplicate
                    existing = db.query(Notification).filter(
                        Notification.organization_id == org_id,
                        Notification.employee_id == r_id,
                        Notification.title == "Work Authorization Expiry Warning",
                        Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                        Notification.is_deleted == False
                    ).first()
                    
                    if not existing:
                        expiry_date_str = rec.expiry_date.isoformat() if rec.expiry_date is not None else ""
                        notification = Notification(
                            organization_id=org_id,
                            employee_id=r_id,
                            title="Work Authorization Expiry Warning",
                            message=f"Work authorization is expiring on {expiry_date_str}."
                        )
                        db.add(notification)
                        count += 1
                        
        db.commit()
        return count

    def check_document_expiries(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Finds documents expiring within the configured window (e.g. 30 days),
        creates an alert, and sends a notification.
        """
        from app.database.models.document import HRDocument, HRDocumentExpiryAlert
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        # Expiry window: 30 days
        expiry_threshold = date.today() + timedelta(days=30)
        count = 0

        for current_org_id in org_ids:
            expiring_docs = db.query(HRDocument).filter(
                HRDocument.organization_id == current_org_id,
                HRDocument.expiry_date != None,
                HRDocument.expiry_date <= expiry_threshold,
                HRDocument.expiry_date >= date.today(),
                HRDocument.is_deleted == False
            ).all()
            
            for doc in expiring_docs:
                existing_alert = db.query(HRDocumentExpiryAlert).filter(
                    HRDocumentExpiryAlert.document_id == doc.id,
                    HRDocumentExpiryAlert.days_until_expiry == 30,
                    HRDocumentExpiryAlert.is_deleted == False
                ).first()
                
                if not existing_alert:
                    alert = HRDocumentExpiryAlert(
                        organization_id=current_org_id,
                        document_id=doc.id,
                        alert_date=date.today(),
                        days_until_expiry=30,
                        created_by=actor.id if actor else None,
                        updated_by=actor.id if actor else None
                    )
                    db.add(alert)
                    
                    if doc.employee_id:
                        notification = Notification(
                            organization_id=current_org_id,
                            employee_id=doc.employee_id,
                            title="Document Expiring Soon",
                            message=f"Your document '{doc.name}' is scheduled to expire on {doc.expiry_date}. Please upload a new version."
                        )
                        db.add(notification)
                    count += 1
                
        db.commit()
        return count

    def expense_approval_reminder(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Finds expense claims pending manager or finance approval beyond 3 days,
        and creates reminder notifications for the respective approvers or employees.
        """
        from app.database.models.expense import HRExpenseClaim
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from datetime import datetime, timezone, timedelta
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        # Configurable age threshold: 3 days. For testing, we can check for 0 days by adjusting the query
        # or checking if created_at exists. Let's use 3 days as standard:
        threshold = datetime.now(timezone.utc) - timedelta(days=3)
        count = 0

        for current_org_id in org_ids:
            # Find claims pending manager (Pending) or finance (Approved) older than threshold
            pending_claims = db.query(HRExpenseClaim).filter(
                HRExpenseClaim.organization_id == current_org_id,
                HRExpenseClaim.status.in_(["Pending", "Approved"]),
                HRExpenseClaim.created_at <= threshold,
                HRExpenseClaim.is_deleted == False
            ).all()
            
            for claim in pending_claims:
                # If status is "Pending", remind the department manager
                if claim.status == "Pending":
                    from app.database.models.auth import Employee
                    from app.database.models.hr import Department
                    emp = db.query(Employee).filter(Employee.id == claim.employee_id).first()
                    manager_id = None
                    if emp and emp.department_id:
                        dept = db.query(Department).filter(Department.id == emp.department_id).first()
                        if dept:
                            manager_id = dept.manager_id
                    
                    if emp and manager_id:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=manager_id,
                            title="Expense Claim Pending Approval",
                            message=f"Expense claim for {emp.first_name} {emp.last_name} totaling {claim.total_amount} {claim.currency} is pending your approval."
                        )
                        db.add(notif)
                        count += 1
                # If status is "Approved", remind the Admin/Finance
                elif claim.status == "Approved":
                    from app.database.models.auth import Employee, Role, employee_roles
                    admins = db.query(Employee).join(employee_roles).join(Role).filter(
                        Role.name == "Administrator",
                        Employee.organization_id == current_org_id,
                        Employee.is_deleted == False
                    ).all()
                    
                    for admin in admins:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=admin.id,
                            title="Expense Claim Pending Finance Approval",
                            message=f"Expense claim for claim ID {claim.id} totaling {claim.total_amount} {claim.currency} is pending finance approval."
                        )
                        db.add(notif)
                        count += 1
                        
        db.commit()
        return count

    def payroll_run_reminder(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Aegra job: Reminds Admins to run payroll if today is >= day 25 and no completed run exists for the current month."""
        from datetime import date
        from app.database.models.organization import Organization
        from app.database.models.auth import Employee, Role, employee_roles
        from app.database.models.payroll import HRPayrollRun
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        
        today = date.today()
        # Only notify if we are in the last week of the month (>= day 25)
        if today.day < 25:
            return 0

        current_period = today.strftime("%Y-%m")
        count = 0

        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        for current_org_id in org_ids:
            # Check if a completed payroll run already exists for the current month
            run_exists = db.query(HRPayrollRun).filter(
                HRPayrollRun.organization_id == current_org_id,
                HRPayrollRun.pay_period == current_period,
                HRPayrollRun.run_status == "Completed",
                HRPayrollRun.is_deleted == False
            ).first()

            if not run_exists:
                # Find all Administrators for this organization
                admins = db.query(Employee).join(employee_roles).join(Role).filter(
                    Role.name == "Administrator",
                    Employee.organization_id == current_org_id,
                    Employee.is_deleted == False
                ).all()

                for admin in admins:
                    # Check if a reminder for this period already exists
                    dup_notif = db.query(Notification).filter(
                        Notification.organization_id == current_org_id,
                        Notification.employee_id == admin.id,
                        Notification.title == "Payroll Cutoff Reminder",
                        Notification.is_deleted == False
                    ).first()
                    
                    if not dup_notif:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=admin.id,
                            title="Payroll Cutoff Reminder",
                            message=f"Please trigger the payroll run for the period {current_period}. The month-end cutoff is approaching."
                        )
                        db.add(notif)
                        count += 1
        
        db.commit()
        return count

    def stale_candidate_reminder(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Finds candidates that have stayed in the same pipeline stage for more than 14 days without movement,
        and creates notifications for the organization's recruiters/admins.
        """
        from app.database.models.recruiting import HRCandidate, HRCandidateStageHistory
        from app.database.models.organization import Organization
        from app.database.models.auth import employee_roles, Role
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from datetime import datetime, timezone, timedelta
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        threshold_date = datetime.now(timezone.utc) - timedelta(days=14)

        for current_org_id in org_ids:
            candidates = db.query(HRCandidate).filter(
                HRCandidate.organization_id == current_org_id,
                HRCandidate.is_deleted == False
            ).all()

            for cand in candidates:
                last_history = db.query(HRCandidateStageHistory).filter(
                    HRCandidateStageHistory.candidate_id == cand.id,
                    HRCandidateStageHistory.is_deleted == False
                ).order_by(HRCandidateStageHistory.entered_at.desc()).first()

                last_move_time = last_history.entered_at if last_history else cand.created_at
                
                if last_move_time.tzinfo is None:
                    last_move_time = last_move_time.replace(tzinfo=timezone.utc)

                if last_move_time < threshold_date:
                    recruiters = db.query(Employee).join(employee_roles).join(Role).filter(
                        Role.name.in_(["Recruiter", "Administrator"]),
                        Employee.organization_id == current_org_id,
                        Employee.is_deleted == False
                    ).all()

                    for rec in recruiters:
                        dup_notif = db.query(Notification).filter(
                            Notification.organization_id == current_org_id,
                            Notification.employee_id == rec.id,
                            Notification.title == "Stale Candidate Reminder",
                            Notification.message.like(f"%{cand.name}%"),
                            Notification.is_deleted == False
                        ).first()

                        if not dup_notif:
                            notif = Notification(
                                organization_id=current_org_id,
                                employee_id=rec.id,
                                title="Stale Candidate Reminder",
                                message=f"Candidate '{cand.name}' has been in the current stage for over 14 days without movement."
                            )
                            db.add(notif)
                            count += 1
        db.commit()
        return count

    def offer_expiry_check(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Checks for Sent offers that have passed their start_date (or standard response window) without resolution,
        and marks them as Expired.
        """
        from app.database.models.recruiting import HROffer
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from datetime import date
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()

        for current_org_id in org_ids:
            offers = db.query(HROffer).filter(
                HROffer.organization_id == current_org_id,
                HROffer.status == "Sent",
                HROffer.is_deleted == False
            ).all()

            for offer in offers:
                if offer.start_date <= today:
                    offer.status = "Expired"
                    offer.touch()
                    db.add(offer)
                    
                    create_audit_entry(
                        db=db,
                        organization_id=current_org_id,
                        actor_id=None,
                        action="TRANSITION_OFFER_STATUS",
                        entity_name="HROffer",
                        entity_id=offer.id,
                        new_values={"status": "Expired"}
                    )
                    count += 1
        db.commit()
        return count


    def onboarding_task_overdue_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Scans for pending/in-progress required tasks on active onboarding/offboarding instances
        where the instance started/initiated more than 7 days ago.
        Sends a notification alert to the respective task owner (or the assignee employee).
        """
        from app.database.models.onboarding_offboarding import (
            HROnboardingInstance,
            HROnboardingInstanceTask,
            HROffboardingInstance,
            HROffboardingInstanceTask,
        )
        from app.database.models.operation import Notification
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from datetime import datetime, timezone, timedelta
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        threshold_date = datetime.now(timezone.utc) - timedelta(days=7)

        for current_org_id in org_ids:
            # 1. Onboarding Instances
            onb_instances = db.query(HROnboardingInstance).filter(
                HROnboardingInstance.organization_id == current_org_id,
                HROnboardingInstance.status == "In Progress",
                HROnboardingInstance.is_deleted == False
            ).all()

            for inst in onb_instances:
                started_time = inst.started_at
                if started_time.tzinfo is None:
                    started_time = started_time.replace(tzinfo=timezone.utc)
                if started_time < threshold_date:
                    # Find pending required tasks
                    pending_tasks = db.query(HROnboardingInstanceTask).filter(
                        HROnboardingInstanceTask.instance_id == inst.id,
                        HROnboardingInstanceTask.is_required == True,
                        HROnboardingInstanceTask.status.in_(["Pending", "In Progress"]),
                        HROnboardingInstanceTask.is_deleted == False
                    ).all()

                    if pending_tasks:
                        dup_notif = db.query(Notification).filter(
                            Notification.organization_id == current_org_id,
                            Notification.employee_id == inst.employee_id,
                            Notification.title == "Overdue Onboarding Tasks",
                            Notification.is_deleted == False
                        ).first()

                        if not dup_notif:
                            notif = Notification(
                                organization_id=current_org_id,
                                employee_id=inst.employee_id,
                                title="Overdue Onboarding Tasks",
                                message="You have pending required onboarding tasks. Please complete them."
                            )
                            db.add(notif)
                            count += 1

            # 2. Offboarding Instances
            offb_instances = db.query(HROffboardingInstance).filter(
                HROffboardingInstance.organization_id == current_org_id,
                HROffboardingInstance.status == "In Progress",
                HROffboardingInstance.is_deleted == False
            ).all()

            for inst in offb_instances:
                initiated_time = inst.initiated_at
                if initiated_time.tzinfo is None:
                    initiated_time = initiated_time.replace(tzinfo=timezone.utc)
                if initiated_time < threshold_date:
                    # Find pending required tasks
                    pending_tasks = db.query(HROffboardingInstanceTask).filter(
                        HROffboardingInstanceTask.instance_id == inst.id,
                        HROffboardingInstanceTask.is_required == True,
                        HROffboardingInstanceTask.status.in_(["Pending", "In Progress"]),
                        HROffboardingInstanceTask.is_deleted == False
                    ).all()

                    if pending_tasks:
                        from app.database.models.auth import Role, employee_roles
                        admin_user = db.query(Employee).join(employee_roles).join(Role).filter(
                            Role.organization_id == current_org_id,
                            Role.name == "Administrator",
                            Employee.is_deleted == False
                        ).first()
                        
                        recipient_id = admin_user.id if admin_user else inst.employee_id

                        dup_notif = db.query(Notification).filter(
                            Notification.organization_id == current_org_id,
                            Notification.employee_id == recipient_id,
                            Notification.title == "Overdue Offboarding Tasks",
                            Notification.is_deleted == False
                        ).first()

                        if not dup_notif:
                            notif = Notification(
                                organization_id=current_org_id,
                                employee_id=recipient_id,
                                title="Overdue Offboarding Tasks",
                                message="Offboarding instance for employee has pending required tasks."
                            )
                            db.add(notif)
                            count += 1

        db.commit()
        return count

    def visa_expiry_check_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Checks for visas expiring within 30 days and notifies the employee and Admins."""
        from app.database.models.analytics_engagement_extensions import HRVisaRecord
        from app.database.models.auth import Role, employee_roles
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()
        threshold = today + timedelta(days=30)

        for current_org_id in org_ids:
            # Query administrators
            admins = db.query(Employee).join(employee_roles).join(Role).filter(
                Role.organization_id == current_org_id,
                Role.name == "Administrator",
                Employee.is_deleted == False
            ).all()

            visas = db.query(HRVisaRecord).filter(
                HRVisaRecord.organization_id == current_org_id,
                HRVisaRecord.expiry_date >= today,
                HRVisaRecord.expiry_date <= threshold,
                HRVisaRecord.is_deleted == False
            ).all()

            for visa in visas:
                recipients = [visa.employee] if visa.employee is not None else []
                recipients.extend(admins)
                recipient_ids = {r.id for r in recipients if r is not None}

                for r_id in recipient_ids:
                    # Check duplicate for today
                    dup = db.query(Notification).filter(
                        Notification.organization_id == current_org_id,
                        Notification.employee_id == r_id,
                        Notification.title == "Visa Expiry Warning",
                        Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                        Notification.is_deleted == False
                    ).first()

                    if not dup:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=r_id,
                            title="Visa Expiry Warning",
                            message=f"Visa for employee is expiring on {visa.expiry_date.isoformat()}."
                        )
                        db.add(notif)
                        count += 1

        db.commit()
        return count

    def contract_expiry_check_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Checks for contingent worker contracts ending within 14 days and alerts Admins."""
        from app.database.models.analytics_engagement_extensions import HRContingentWorker
        from app.database.models.auth import Role, employee_roles
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()
        threshold = today + timedelta(days=14)

        for current_org_id in org_ids:
            admins = db.query(Employee).join(employee_roles).join(Role).filter(
                Role.organization_id == current_org_id,
                Role.name == "Administrator",
                Employee.is_deleted == False
            ).all()

            workers = db.query(HRContingentWorker).filter(
                HRContingentWorker.organization_id == current_org_id,
                HRContingentWorker.contract_end >= today,
                HRContingentWorker.contract_end <= threshold,
                HRContingentWorker.status == "Active",
                HRContingentWorker.is_deleted == False
            ).all()

            for w in workers:
                for admin in admins:
                    dup = db.query(Notification).filter(
                        Notification.organization_id == current_org_id,
                        Notification.employee_id == admin.id,
                        Notification.title == "Contract Expiry Warning",
                        Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                        Notification.is_deleted == False
                    ).first()

                    if not dup:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=admin.id,
                            title="Contract Expiry Warning",
                            message=f"Contract for contractor '{w.name}' is expiring on {w.contract_end.isoformat()}."
                        )
                        db.add(notif)
                        count += 1

        db.commit()
        return count

    def benefits_enrollment_window_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Sends open enrollment window reminders to all employees for active benefit plans."""
        from app.database.models.analytics_engagement_extensions import HRBenefitPlan
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()

        for current_org_id in org_ids:
            plans = db.query(HRBenefitPlan).filter(
                HRBenefitPlan.organization_id == current_org_id,
                HRBenefitPlan.open_enrollment_start <= today,
                HRBenefitPlan.open_enrollment_end >= today,
                HRBenefitPlan.status == "Active",
                HRBenefitPlan.is_deleted == False
            ).all()

            if not plans:
                continue

            employees = db.query(Employee).filter(
                Employee.organization_id == current_org_id,
                Employee.is_active == True,
                Employee.is_deleted == False
            ).all()

            for plan in plans:
                for emp in employees:
                    dup = db.query(Notification).filter(
                        Notification.organization_id == current_org_id,
                        Notification.employee_id == emp.id,
                        Notification.title == "Benefits Open Enrollment",
                        Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                        Notification.is_deleted == False
                    ).first()

                    if not dup:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=emp.id,
                            title="Benefits Open Enrollment",
                            message=f"Open enrollment window is now active for benefit plan '{plan.plan_name}'."
                        )
                        db.add(notif)
                        count += 1

        db.commit()
        return count

    def statutory_filing_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Reminds Admins and Ethics/Compliance Officers of upcoming filing deadlines
        per the pack's filing templates.
        """
        from app.database.models.compliance_pack import HRCompliancePack, HRPackFilingTemplate
        from app.database.models.auth import Employee, Role, employee_roles
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        import sqlalchemy as sa
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()

        for current_org_id in org_ids:
            admins = db.query(Employee).join(employee_roles).join(Role).filter(
                Role.organization_id == current_org_id,
                Role.name.in_(["Administrator", "Ethics/Compliance Officer"]),
                Employee.is_deleted == False
            ).all()

            if not admins:
                continue

            packs = db.query(HRCompliancePack).filter(
                sa.or_(HRCompliancePack.organization_id == current_org_id, HRCompliancePack.organization_id == None),
                HRCompliancePack.is_deleted == False
            ).all()

            for pack in packs:
                templates = db.query(HRPackFilingTemplate).filter(
                    HRPackFilingTemplate.pack_id == pack.id,
                    HRPackFilingTemplate.is_deleted == False
                ).all()

                for temp in templates:
                    for admin in admins:
                        dup = db.query(Notification).filter(
                            Notification.organization_id == current_org_id,
                            Notification.employee_id == admin.id,
                            Notification.title == f"Statutory Filing Reminder: {temp.filing_name}",
                            Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                            Notification.is_deleted == False
                        ).first()

                        if not dup:
                            notif = Notification(
                                organization_id=current_org_id,
                                employee_id=admin.id,
                                title=f"Statutory Filing Reminder: {temp.filing_name}",
                                message=f"Filing reminder: '{temp.filing_name}' ({temp.recurrence}) is due for country {pack.country_code}."
                            )
                            db.add(notif)
                            count += 1

        db.commit()
        return count

    def posh_inquiry_deadline_reminder(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Flags POSH complaints approaching their 90-day statutory inquiry deadline.
        Sends notifications to assigned committee members and Ethics/Compliance Officers.
        """
        from app.database.models.talent_lifecycle_compliance import HRPoshComplaint, HRPoshComplaintCommitteeMember
        from app.database.models.auth import Employee, Role, employee_roles
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        import sqlalchemy as sa

        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()
        alert_cutoff = today + timedelta(days=14)

        for current_org_id in org_ids:
            # Get Ethics/Compliance Officers
            officers = db.query(Employee).join(employee_roles).join(Role).filter(
                Role.organization_id == current_org_id,
                Role.name == "Ethics/Compliance Officer",
                Employee.is_deleted == False
            ).all()

            # Find complaints nearing deadline (within 14 days and not closed)
            complaints = db.query(HRPoshComplaint).filter(
                HRPoshComplaint.organization_id == current_org_id,
                HRPoshComplaint.status != "Closed",
                HRPoshComplaint.inquiry_deadline <= alert_cutoff,
                HRPoshComplaint.is_deleted == False
            ).all()

            for comp in complaints:
                # Find assigned committee members
                committee = db.query(Employee).join(HRPoshComplaintCommitteeMember).filter(
                    HRPoshComplaintCommitteeMember.complaint_id == comp.id,
                    HRPoshComplaintCommitteeMember.is_deleted == False,
                    Employee.is_deleted == False
                ).all()

                recipients = list(set(officers + committee))
                for rec in recipients:
                    dup = db.query(Notification).filter(
                        Notification.organization_id == current_org_id,
                        Notification.employee_id == rec.id,
                        Notification.title == "POSH Complaint Inquiry Deadline Reminder",
                        Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                        Notification.is_deleted == False
                    ).first()

                    if not dup:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=rec.id,
                            title="POSH Complaint Inquiry Deadline Reminder",
                            message=f"Reminder: POSH complaint inquiry (ID: {comp.id}) deadline is {comp.inquiry_deadline} (90-day limit)."
                        )
                        db.add(notif)
                        count += 1
        db.commit()
        return count

    def background_verification_pending_reminder(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Flags BGV checks stuck in 'Pending' or 'In Progress' beyond 14 days.
        Sends notifications to Recruiters/Admins.
        """
        from app.database.models.talent_lifecycle_compliance import HRBackgroundVerificationCheck
        from app.database.models.auth import Employee, Role, employee_roles
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        import sqlalchemy as sa

        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()
        pending_cutoff = datetime.now(timezone.utc) - timedelta(days=14)

        for current_org_id in org_ids:
            # Get Admins/Recruiters
            recruiters = db.query(Employee).join(employee_roles).join(Role).filter(
                Role.organization_id == current_org_id,
                Role.name.in_(["Administrator", "Recruiter"]),
                Employee.is_deleted == False
            ).all()

            if not recruiters:
                continue

            # Find pending BGV checks stuck beyond 14 days
            bgv_checks = db.query(HRBackgroundVerificationCheck).filter(
                HRBackgroundVerificationCheck.organization_id == current_org_id,
                HRBackgroundVerificationCheck.status.in_(["Pending", "In Progress"]),
                HRBackgroundVerificationCheck.initiated_at <= pending_cutoff,
                HRBackgroundVerificationCheck.is_deleted == False
            ).all()

            for check in bgv_checks:
                for rec in recruiters:
                    dup = db.query(Notification).filter(
                        Notification.organization_id == current_org_id,
                        Notification.employee_id == rec.id,
                        Notification.title == "BGV Check Pending Alert",
                        Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                        Notification.is_deleted == False
                    ).first()

                    if not dup:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=rec.id,
                            title="BGV Check Pending Alert",
                            message=f"Alert: BGV check type '{check.check_type}' (Vendor: {check.vendor_reference}) has been pending/in progress since {check.initiated_at.date()}."
                        )
                        db.add(notif)
                        count += 1
        db.commit()
        return count

    def loa_extension_reminder(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        """Flags LOA cases approaching their expected_end_date without extension or closure,
        notifying HR/Health-Safety role.
        """
        from app.database.models.loa import HRLoaCase
        from app.database.models.auth import Employee, Role, employee_roles
        from app.database.models.organization import Organization
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        import sqlalchemy as sa

        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()
        seven_days_later = today + timedelta(days=7)

        for current_org_id in org_ids:
            # Get Health & Safety / Admins
            hs_officers = db.query(Employee).join(employee_roles).join(Role).filter(
                Role.organization_id == current_org_id,
                Role.name.in_(["Administrator", "Health & Safety Officer"]),
                Employee.is_deleted == False
            ).all()

            if not hs_officers:
                continue

            # Find active/requested/approved LOA cases nearing expected_end_date (<= 7 days from now)
            loa_cases = db.query(HRLoaCase).filter(
                HRLoaCase.organization_id == current_org_id,
                HRLoaCase.status.in_(["Active", "Requested", "Approved"]),
                HRLoaCase.expected_end_date <= seven_days_later,
                HRLoaCase.expected_end_date >= today,
                HRLoaCase.is_deleted == False
            ).all()

            for case in loa_cases:
                for officer in hs_officers:
                    dup = db.query(Notification).filter(
                        Notification.organization_id == current_org_id,
                        Notification.employee_id == officer.id,
                        Notification.title == "LOA Extension Reminder",
                        Notification.created_at >= datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
                        Notification.is_deleted == False
                    ).first()

                    if not dup:
                        notif = Notification(
                            organization_id=current_org_id,
                            employee_id=officer.id,
                            title="LOA Extension Reminder",
                            message=f"Reminder: Leave of Absence case (ID: {case.id}) for Employee {case.employee.first_name} {case.employee.last_name} is approaching its expected end date on {case.expected_end_date}."
                        )
                        db.add(notif)
                        count += 1
        db.commit()
        return count

    def loan_recovery_reminder(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        from app.database.models.scale_features import HREmployeeLoan, HRSalaryAdvanceRequest
        from app.database.models.auth import Employee, Role, employee_roles
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.organization import Organization
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()

        for current_org_id in org_ids:
            # Find Admin / Finance officers
            finance_officers = db.query(Employee).join(employee_roles).join(Role).filter(
                Role.organization_id == current_org_id,
                Role.name.in_(["Administrator", "Finance"]),
                Employee.is_deleted == False
            ).all()

            if not finance_officers:
                continue

            # Check for loans with outstanding balance
            loans = db.query(HREmployeeLoan).filter(
                HREmployeeLoan.organization_id == current_org_id,
                HREmployeeLoan.outstanding_balance > 0,
                HREmployeeLoan.is_deleted == False
            ).all()

            for loan in loans:
                for officer in finance_officers:
                    notif = Notification(
                        organization_id=current_org_id,
                        employee_id=officer.id,
                        title="Loan Repayment Due Alert",
                        message=f"Loan repayment installment of {loan.repayment_schedule.get('installment_amount')} is pending for employee ID {loan.employee_id}."
                    )
                    db.add(notif)
                    count += 1

        db.commit()
        return count

    def alumni_reengagement_check(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        from app.database.models.scale_features import HRAlumniRecord
        from app.database.models.auth import Employee, Role, employee_roles
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.organization import Organization
        
        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()

        for current_org_id in org_ids:
            # Find Admin / Recruiter officers
            recruiters = db.query(Employee).join(employee_roles).join(Role).filter(
                Role.organization_id == current_org_id,
                Role.name.in_(["Administrator", "Recruiter"]),
                Employee.is_deleted == False
            ).all()

            if not recruiters:
                continue

            # Check for alumni opted in for reengagement
            alumni_records = db.query(HRAlumniRecord).filter(
                HRAlumniRecord.organization_id == current_org_id,
                HRAlumniRecord.alumni_network_opt_in == True,
                HRAlumniRecord.is_deleted == False
            ).all()

            for alumni in alumni_records:
                for recruiter in recruiters:
                    notif = Notification(
                        organization_id=current_org_id,
                        employee_id=recruiter.id,
                        title="Alumni Re-engagement Suggestion",
                        message=f"Suggest re-engaging former employee (Alumni ID: {alumni.id}) who is eligible for rehire."
                    )
                    db.add(notif)
                    count += 1

        db.commit()
        return count

    def comp_cycle_pending_recommendations_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        from app.database.models.compensation_planning import HRCompCycle, HRMeritRecommendation
        from app.database.models.auth import Employee
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.organization import Organization

        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()

        for current_org_id in org_ids:
            open_cycles = db.query(HRCompCycle).filter(
                HRCompCycle.organization_id == current_org_id,
                HRCompCycle.status.in_(["Open", "Planning"]),
                HRCompCycle.is_deleted == False
            ).all()

            for cycle in open_cycles:
                # Find unsubmitted / draft merit recommendations or pending managers
                pending_recs = db.query(HRMeritRecommendation).filter(
                    HRMeritRecommendation.comp_cycle_id == cycle.id,
                    HRMeritRecommendation.status.in_(["Draft", "Submitted"]),
                    HRMeritRecommendation.is_deleted == False
                ).all()

                for rec in pending_recs:
                    notif = Notification(
                        organization_id=current_org_id,
                        employee_id=rec.manager_id,
                        title="Merit Cycle Recommendation Reminder",
                        message=f"Reminder: Please finalize merit recommendation for employee ID {rec.employee_id} in compensation cycle '{cycle.cycle_name}'."
                    )
                    db.add(notif)
                    count += 1

        db.commit()
        return count

    def succession_pool_stale_review_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        from app.database.models.succession import HRSuccessionPool
        from app.database.models.auth import Role, employee_roles
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.organization import Organization

        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        stale_threshold = datetime.now(timezone.utc) - timedelta(days=365)

        for current_org_id in org_ids:
            pools = db.query(HRSuccessionPool).filter(
                HRSuccessionPool.organization_id == current_org_id,
                HRSuccessionPool.is_deleted == False
            ).all()

            for pool in pools:
                is_stale = False
                if pool.last_reviewed_at is None:
                    if pool.created_at <= stale_threshold:
                        is_stale = True
                elif pool.last_reviewed_at <= stale_threshold:
                    is_stale = True

                if is_stale:
                    admin_role = db.query(Role).filter(
                        Role.organization_id == current_org_id,
                        Role.name == "Administrator",
                        Role.is_deleted == False
                    ).first()

                    if admin_role:
                        admins = db.query(Employee).join(employee_roles).filter(
                            employee_roles.c.role_id == admin_role.id,
                            Employee.organization_id == current_org_id,
                            Employee.is_deleted == False
                        ).all()
                        for admin in admins:
                            notif = Notification(
                                organization_id=current_org_id,
                                employee_id=admin.id,
                                title="Stale Succession Pool Review Alert",
                                message=f"Succession pool for position ID {pool.position_id} has not been reviewed in over 12 months. Please conduct a succession review."
                            )
                            db.add(notif)
                            count += 1

        db.commit()
        return count

    def certification_expiry_check_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        from app.database.models.lms import HREmployeeCertification, HRCertification
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.organization import Organization

        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        expiry_threshold = date.today() + timedelta(days=30)

        for current_org_id in org_ids:
            expiring_certs = db.query(HREmployeeCertification).filter(
                HREmployeeCertification.organization_id == current_org_id,
                HREmployeeCertification.expires_at <= expiry_threshold,
                HREmployeeCertification.status.in_(["Active", "Renewal Due"]),
                HREmployeeCertification.is_deleted == False
            ).all()

            for cert in expiring_certs:
                cert.status = "Renewal Due"
                notif = Notification(
                    organization_id=current_org_id,
                    employee_id=cert.employee_id,
                    title="Certification Expiring Soon",
                    message=f"Your certification (ID: {cert.certification_id}) expires on {cert.expires_at}. Please renew it."
                )
                db.add(notif)
                count += 1

        db.commit()
        return count

    def mandatory_training_overdue_reminder_task(self, db: Session, organization_id: UUID, actor: Optional[Employee]) -> int:
        from app.database.models.lms import HRCourseEnrollment, HRCourse
        from app.integrations.tasks import SYSTEM_ORGANIZATION_ID
        from app.database.models.organization import Organization

        org_ids = [organization_id]
        if organization_id == SYSTEM_ORGANIZATION_ID:
            active_orgs = db.query(Organization).filter(
                Organization.is_active == True,
                Organization.is_deleted == False
            ).all()
            org_ids = [org.id for org in active_orgs]

        count = 0
        today = date.today()

        for current_org_id in org_ids:
            overdue_enrollments = db.query(HRCourseEnrollment).join(HRCourse).filter(
                HRCourseEnrollment.organization_id == current_org_id,
                HRCourse.is_mandatory == True,
                HRCourseEnrollment.due_date < today,
                HRCourseEnrollment.completed_at == None,
                HRCourseEnrollment.is_deleted == False
            ).all()

            for en in overdue_enrollments:
                en.status = "Overdue"
                notif = Notification(
                    organization_id=current_org_id,
                    employee_id=en.employee_id,
                    title="Mandatory Training Overdue Alert",
                    message=f"Your mandatory training course (ID: {en.course_id}) was due on {en.due_date} and is now overdue. Please complete it immediately."
                )
                db.add(notif)
                count += 1

        db.commit()
        return count


background_workflows = BackgroundWorkflows()

