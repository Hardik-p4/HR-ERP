import time
import uuid
import logging
import asyncio
from app.security.lock import acquire_lock
from app.security.rate_limit import r_client, REDIS_AVAILABLE
from app.database.session.session import SessionLocal
from app.services.workflows.background_jobs import background_workflows
from app.security.audit.service import create_audit_entry

# Sentinel org used for system-initiated (no real actor) audit entries
_SYSTEM_ORG_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")

logger = logging.getLogger(__name__)

# Background jobs metadata config mapping: interval (seconds), service action, and audit codes.
JOBS = {
    "reconcile_attendance": {
        "interval": 86400,  # 24 hours
        "action": "reconcile_attendance",
        "audit_success": "JOB_RUN_ATTENDANCE_RECONCILE_SUCCESS",
        "audit_failure": "JOB_RUN_ATTENDANCE_RECONCILE_FAILURE"
    },
    "accrue_leave_balances": {
        "interval": 2592000,  # 30 days
        "action": "accrue_leave_balances",
        "audit_success": "JOB_RUN_LEAVE_ACCRUAL_SUCCESS",
        "audit_failure": "JOB_RUN_LEAVE_ACCRUAL_FAILURE"
    },
    "send_leave_reminders": {
        "interval": 86400,  # 24 hours
        "action": "send_leave_reminders",
        "audit_success": "JOB_RUN_LEAVE_REMINDERS_SUCCESS",
        "audit_failure": "JOB_RUN_LEAVE_REMINDERS_FAILURE"
    },
    "check_asset_expiries": {
        "interval": 86400,  # 24 hours
        "action": "check_asset_expiries",
        "audit_success": "JOB_RUN_ASSET_EXPIRIES_SUCCESS",
        "audit_failure": "JOB_RUN_ASSET_EXPIRIES_FAILURE"
    },
    "trigger_performance_cycle": {
        "interval": 7776000,  # 90 days
        "action": "trigger_performance_cycle",
        "audit_success": "JOB_RUN_PERFORMANCE_CYCLE_SUCCESS",
        "audit_failure": "JOB_RUN_PERFORMANCE_CYCLE_FAILURE"
    },
    "check_document_expiries": {
        "interval": 86400,  # 24 hours
        "action": "check_document_expiries",
        "audit_success": "JOB_RUN_DOCUMENT_EXPIRIES_SUCCESS",
        "audit_failure": "JOB_RUN_DOCUMENT_EXPIRIES_FAILURE"
    },
    "expense_approval_reminder": {
        "interval": 86400,  # 24 hours
        "action": "expense_approval_reminder",
        "audit_success": "JOB_RUN_EXPENSE_APPROVAL_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_EXPENSE_APPROVAL_REMINDER_FAILURE"
    },
    "payroll_run_reminder": {
        "interval": 86400,  # 24 hours
        "action": "payroll_run_reminder",
        "audit_success": "JOB_RUN_PAYROLL_RUN_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_PAYROLL_RUN_REMINDER_FAILURE"
    },
    "stale_candidate_reminder": {
        "interval": 86400,  # 24 hours
        "action": "stale_candidate_reminder",
        "audit_success": "JOB_RUN_STALE_CANDIDATE_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_STALE_CANDIDATE_REMINDER_FAILURE"
    },
    "offer_expiry_check": {
        "interval": 86400,  # 24 hours
        "action": "offer_expiry_check",
        "audit_success": "JOB_RUN_OFFER_EXPIRY_CHECK_SUCCESS",
        "audit_failure": "JOB_RUN_OFFER_EXPIRY_CHECK_FAILURE"
    },
    "onboarding_task_overdue_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "onboarding_task_overdue_reminder_task",
        "audit_success": "JOB_RUN_ONBOARDING_TASK_OVERDUE_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_ONBOARDING_TASK_OVERDUE_REMINDER_FAILURE"
    },
    "review_response_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "review_response_reminder_task",
        "audit_success": "JOB_RUN_REVIEW_RESPONSE_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_REVIEW_RESPONSE_REMINDER_FAILURE"
    },
    "return_to_work_checkin_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "return_to_work_checkin_reminder_task",
        "audit_success": "JOB_RUN_RETURN_TO_WORK_CHECKIN_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_RETURN_TO_WORK_CHECKIN_REMINDER_FAILURE"
    },
    "compliance_obligation_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "compliance_obligation_reminder_task",
        "audit_success": "JOB_RUN_COMPLIANCE_OBLIGATION_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_COMPLIANCE_OBLIGATION_REMINDER_FAILURE"
    },
    "work_authorization_expiry_check_task": {
        "interval": 86400,  # 24 hours
        "action": "work_authorization_expiry_check_task",
        "audit_success": "JOB_RUN_WORK_AUTHORIZATION_EXPIRY_CHECK_SUCCESS",
        "audit_failure": "JOB_RUN_WORK_AUTHORIZATION_EXPIRY_CHECK_FAILURE"
    },
    "visa_expiry_check_task": {
        "interval": 86400,  # 24 hours
        "action": "visa_expiry_check_task",
        "audit_success": "JOB_RUN_VISA_EXPIRY_CHECK_SUCCESS",
        "audit_failure": "JOB_RUN_VISA_EXPIRY_CHECK_FAILURE"
    },
    "contract_expiry_check_task": {
        "interval": 86400,  # 24 hours
        "action": "contract_expiry_check_task",
        "audit_success": "JOB_RUN_CONTRACT_EXPIRY_CHECK_SUCCESS",
        "audit_failure": "JOB_RUN_CONTRACT_EXPIRY_CHECK_FAILURE"
    },
    "benefits_enrollment_window_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "benefits_enrollment_window_reminder_task",
        "audit_success": "JOB_RUN_BENEFITS_ENROLLMENT_WINDOW_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_BENEFITS_ENROLLMENT_WINDOW_REMINDER_FAILURE"
    },
    "statutory_filing_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "statutory_filing_reminder_task",
        "audit_success": "JOB_RUN_STATUTORY_FILING_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_STATUTORY_FILING_REMINDER_FAILURE"
    },
    "posh_inquiry_deadline_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "posh_inquiry_deadline_reminder",
        "audit_success": "JOB_RUN_POSH_DEADLINE_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_POSH_DEADLINE_REMINDER_FAILURE"
    },
    "background_verification_pending_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "background_verification_pending_reminder",
        "audit_success": "JOB_RUN_BGV_PENDING_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_BGV_PENDING_REMINDER_FAILURE"
    },
    "loa_extension_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "loa_extension_reminder",
        "audit_success": "JOB_RUN_LOA_EXTENSION_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_LOA_EXTENSION_REMINDER_FAILURE"
    },
    "loan_recovery_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "loan_recovery_reminder",
        "audit_success": "JOB_RUN_LOAN_RECOVERY_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_LOAN_RECOVERY_REMINDER_FAILURE"
    },
    "alumni_reengagement_check_task": {
        "interval": 86400,  # 24 hours
        "action": "alumni_reengagement_check",
        "audit_success": "JOB_RUN_ALUMNI_REENGAGEMENT_CHECK_SUCCESS",
        "audit_failure": "JOB_RUN_ALUMNI_REENGAGEMENT_CHECK_FAILURE"
    },
    "comp_cycle_pending_recommendations_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "comp_cycle_pending_recommendations_reminder_task",
        "audit_success": "JOB_RUN_COMP_CYCLE_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_COMP_CYCLE_REMINDER_FAILURE"
    },
    "succession_pool_stale_review_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "succession_pool_stale_review_reminder_task",
        "audit_success": "JOB_RUN_SUCCESSION_STALE_REVIEW_REMINDER_SUCCESS",
        "audit_failure": "JOB_RUN_SUCCESSION_STALE_REVIEW_REMINDER_FAILURE"
    },
    "certification_expiry_check_task": {
        "interval": 86400,  # 24 hours
        "action": "certification_expiry_check_task",
        "audit_success": "JOB_RUN_CERTIFICATION_EXPIRY_CHECK_SUCCESS",
        "audit_failure": "JOB_RUN_CERTIFICATION_EXPIRY_CHECK_FAILURE"
    },
    "mandatory_training_overdue_reminder_task": {
        "interval": 86400,  # 24 hours
        "action": "mandatory_training_overdue_reminder_task",
        "audit_success": "JOB_RUN_MANDATORY_TRAINING_OVERDUE_SUCCESS",
        "audit_failure": "JOB_RUN_MANDATORY_TRAINING_OVERDUE_FAILURE"
    }
}

def run_job(job_name: str) -> dict:
    """Executes a single background job with distributed lock checks and auditing."""
    if job_name not in JOBS:
        raise ValueError(f"Unknown job: {job_name}")
        
    job_cfg = JOBS[job_name]
    
    with acquire_lock(job_name, expire_seconds=300) as acquired:
        if not acquired:
            msg = f"Job '{job_name}' skipped: lock is already held."
            logger.info(msg)
            return {"status": "skipped", "message": msg}
            
        db = SessionLocal()
        try:
            action_name = str(job_cfg["action"])
            workflow_fn = getattr(background_workflows, action_name)
            count = workflow_fn(db, _SYSTEM_ORG_ID, None)
            
            audit_success = str(job_cfg["audit_success"])
            create_audit_entry(
                db=db,
                organization_id=_SYSTEM_ORG_ID,
                actor_id=None,
                actor_type="system",
                action=audit_success,
                entity_name="SchedulerJob",
                entity_id=uuid.uuid4(),
                new_values={"job": job_name, "count": count},
            )
            
            # Store last run timestamp in Redis if available
            if REDIS_AVAILABLE and r_client is not None:
                r_client.set(f"scheduler:last_run:{job_name}", str(int(time.time())))
                
            return {"status": "success", "count": count}
        except Exception as e:
            logger.error(f"Error executing job '{job_name}': {e}")
            try:
                db.rollback()
                audit_failure = str(job_cfg["audit_failure"])
                create_audit_entry(
                    db=db,
                    organization_id=_SYSTEM_ORG_ID,
                    actor_id=None,
                    actor_type="system",
                    action=audit_failure,
                    entity_name="SchedulerJob",
                    entity_id=uuid.uuid4(),
                    new_values={"job": job_name, "error": str(e)},
                )
            except Exception as audit_err:
                logger.error(f"Audit logger failure: {audit_err}")
            return {"status": "failed", "error": str(e)}
        finally:
            db.close()

async def scheduler_loop():
    """Background loop checking and triggering jobs when intervals expire."""
    logger.info("Aegra background scheduler loop starting...")
    while True:
        try:
            now = int(time.time())
            for job_name, cfg in JOBS.items():
                last_run = 0
                if REDIS_AVAILABLE and r_client is not None:
                    last_run_str = r_client.get(f"scheduler:last_run:{job_name}")
                    if last_run_str:
                        if isinstance(last_run_str, bytes):
                            last_run_str = last_run_str.decode("utf-8")
                        try:
                            last_run = int(float(str(last_run_str)))
                        except ValueError:
                            last_run = 0
                
                # If interval has elapsed (or first execution)
                interval = cfg["interval"]
                if now - last_run >= interval:
                    logger.info(f"Interval elapsed for '{job_name}'. Triggering run...")
                    # Run in a separate thread to prevent blocking FastAPI request lifecycle
                    await asyncio.to_thread(run_job, job_name)
                    
        except Exception as e:
            logger.error(f"Error in scheduler loop tick: {e}")
            
        await asyncio.sleep(10)  # Check every 10 seconds
