from datetime import date, datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.database.models.analytics_engagement_extensions import HRBenefitPlan, HRBenefitEnrollment, HRBenefitLifeEvent
from app.database.models.auth import Employee
from app.services.pipeline import execute_write_pipeline


def _get_actor(db: Session, organization_id: UUID, actor_id: Optional[UUID]) -> Employee:
    if actor_id:
        actor = db.query(Employee).filter(
            Employee.id == actor_id,
            Employee.organization_id == organization_id,
            Employee.is_deleted == False
        ).first()
        if actor:
            return actor
    return Employee(id=actor_id, organization_id=organization_id)


def report_life_event(
    db: Session,
    organization_id: UUID,
    employee_id: UUID,
    event_type: str,
    event_date: date,
    actor_id: Optional[UUID] = None,
) -> HRBenefitLifeEvent:
    actor = _get_actor(db, organization_id, actor_id)

    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.organization_id == organization_id, Employee.is_deleted == False).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    special_window_end = event_date + timedelta(days=30)

    def repo_execution() -> HRBenefitLifeEvent:
        life_event = HRBenefitLifeEvent(
            organization_id=organization_id,
            employee_id=employee_id,
            event_type=event_type,
            event_date=event_date,
            special_window_end=special_window_end,
            status="Approved",
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(life_event)
        db.flush()
        db.refresh(life_event)
        return life_event

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="REPORT_BENEFIT_LIFE_EVENT",
        audit_entity_name="HRBenefitLifeEvent",
        domain_event_fn=lambda res: None,
    )


def validate_enrollment_window(
    db: Session,
    organization_id: UUID,
    employee_id: UUID,
    plan_id: UUID,
    target_date: Optional[date] = None,
) -> Tuple[bool, str, str]:
    """Validates if enrollment/change is permitted based on open enrollment dates or life event windows."""
    if not target_date:
        target_date = date.today()

    plan = db.query(HRBenefitPlan).filter(
        HRBenefitPlan.id == plan_id,
        HRBenefitPlan.organization_id == organization_id,
        HRBenefitPlan.is_deleted == False
    ).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Benefit plan not found")

    # 1. Check open enrollment window
    if plan.open_enrollment_start and plan.open_enrollment_end:
        if plan.open_enrollment_start <= target_date <= plan.open_enrollment_end:
            return True, "Valid within plan Open Enrollment window.", "Open Enrollment"

    # 2. Check active approved life event special window
    life_event = db.query(HRBenefitLifeEvent).filter(
        HRBenefitLifeEvent.employee_id == employee_id,
        HRBenefitLifeEvent.organization_id == organization_id,
        HRBenefitLifeEvent.status == "Approved",
        HRBenefitLifeEvent.special_window_end >= target_date,
        HRBenefitLifeEvent.is_deleted == False
    ).order_by(HRBenefitLifeEvent.special_window_end.desc()).first()

    if life_event:
        return True, f"Valid within special enrollment window for life event '{life_event.event_type}'.", "Life Event"

    return False, "Enrollment or plan change is not permitted outside of an active open enrollment window or approved life event window.", "None"


def enroll_in_benefit_plan(
    db: Session,
    organization_id: UUID,
    employee_id: UUID,
    plan_id: UUID,
    dependents: Optional[List[Dict[str, Any]]] = None,
    actor_id: Optional[UUID] = None,
) -> HRBenefitEnrollment:
    actor = _get_actor(db, organization_id, actor_id)

    is_valid, reason, window_type = validate_enrollment_window(db, organization_id, employee_id, plan_id)
    if not is_valid:
        raise HTTPException(status_code=400, detail=reason)

    existing = db.query(HRBenefitEnrollment).filter(
        HRBenefitEnrollment.employee_id == employee_id,
        HRBenefitEnrollment.plan_id == plan_id,
        HRBenefitEnrollment.organization_id == organization_id,
        HRBenefitEnrollment.is_deleted == False
    ).first()

    def repo_execution() -> HRBenefitEnrollment:
        if existing:
            existing.status = "Enrolled"
            existing.triggered_by = window_type
            if dependents is not None:
                existing.dependents = dependents
            existing.updated_by = actor_id
            db.flush()
            db.refresh(existing)
            return existing
        else:
            enrollment = HRBenefitEnrollment(
                organization_id=organization_id,
                employee_id=employee_id,
                plan_id=plan_id,
                dependents=dependents,
                status="Enrolled",
                triggered_by=window_type,
                created_by=actor_id,
                updated_by=actor_id,
            )
            db.add(enrollment)
            db.flush()
            db.refresh(enrollment)
            return enrollment

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="ENROLL_BENEFIT_PLAN",
        audit_entity_name="HRBenefitEnrollment",
        domain_event_fn=lambda res: None,
    )
