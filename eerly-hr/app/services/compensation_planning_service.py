from datetime import date
from typing import List, Optional, Dict, Any
from uuid import UUID
from decimal import Decimal
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.database.models.compensation_planning import HRCompCycle, HRCompBudgetPool, HRMeritRecommendation
from app.database.models.payroll import HRCompensationRevision, HRSalaryStructure
from app.database.models.auth import Employee
from app.services.pipeline import execute_write_pipeline
from app.security.context import apply_employee_security_filter


def _get_actor(db: Session, organization_id: UUID, actor_id: Optional[UUID]) -> Employee:
    if actor_id:
        actor = db.query(Employee).filter(
            Employee.id == actor_id,
            Employee.organization_id == organization_id,
            Employee.is_deleted == False
        ).first()
        if actor:
            return actor

    actor = Employee(id=actor_id, organization_id=organization_id)
    return actor


def create_comp_cycle(
    db: Session,
    organization_id: UUID,
    cycle_name: str,
    period: str,
    effective_date: date,
    status: str = "Planning",
    actor_id: Optional[UUID] = None,
) -> HRCompCycle:
    actor = _get_actor(db, organization_id, actor_id)

    def repo_execution() -> HRCompCycle:
        cycle = HRCompCycle(
            organization_id=organization_id,
            cycle_name=cycle_name,
            period=period,
            effective_date=effective_date,
            status=status,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(cycle)
        db.flush()
        return cycle

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="payroll:write",
        entitlement_name="payroll",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="CREATE_COMP_CYCLE",
        audit_entity_name="HRCompCycle",
        domain_event_fn=lambda res: None,
    )


def list_comp_cycles(db: Session, organization_id: UUID) -> List[HRCompCycle]:
    return db.query(HRCompCycle).filter(
        HRCompCycle.organization_id == organization_id,
        HRCompCycle.is_deleted == False
    ).all()


def get_comp_cycle(db: Session, organization_id: UUID, cycle_id: UUID) -> HRCompCycle:
    cycle = db.query(HRCompCycle).filter(
        HRCompCycle.id == cycle_id,
        HRCompCycle.organization_id == organization_id,
        HRCompCycle.is_deleted == False
    ).first()
    if not cycle:
        raise HTTPException(status_code=404, detail="Compensation cycle not found")
    return cycle


def create_budget_pool(
    db: Session,
    organization_id: UUID,
    comp_cycle_id: UUID,
    scope_type: str,
    total_budget_amount: Decimal,
    currency: str = "USD",
    scope_reference_id: Optional[UUID] = None,
    actor_id: Optional[UUID] = None,
) -> HRCompBudgetPool:
    actor = _get_actor(db, organization_id, actor_id)

    cycle = db.query(HRCompCycle).filter(
        HRCompCycle.id == comp_cycle_id,
        HRCompCycle.organization_id == organization_id,
        HRCompCycle.is_deleted == False
    ).first()
    if not cycle:
        raise HTTPException(status_code=404, detail="Compensation cycle not found")

    def repo_execution() -> HRCompBudgetPool:
        pool = HRCompBudgetPool(
            organization_id=organization_id,
            comp_cycle_id=comp_cycle_id,
            scope_type=scope_type,
            scope_reference_id=scope_reference_id,
            total_budget_amount=total_budget_amount,
            currency=currency,
            allocated_amount=Decimal("0.00"),
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(pool)
        db.flush()
        return pool

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="payroll:write",
        entitlement_name="payroll",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="CREATE_COMP_BUDGET_POOL",
        audit_entity_name="HRCompBudgetPool",
        domain_event_fn=lambda res: None,
    )


def list_budget_pools(db: Session, organization_id: UUID, comp_cycle_id: Optional[UUID] = None) -> List[HRCompBudgetPool]:
    query = db.query(HRCompBudgetPool).filter(
        HRCompBudgetPool.organization_id == organization_id,
        HRCompBudgetPool.is_deleted == False
    )
    if comp_cycle_id:
        query = query.filter(HRCompBudgetPool.comp_cycle_id == comp_cycle_id)
    return query.all()


def get_remaining_budget_pool(db: Session, organization_id: UUID, pool_id: UUID) -> Dict[str, Any]:
    pool = db.query(HRCompBudgetPool).filter(
        HRCompBudgetPool.id == pool_id,
        HRCompBudgetPool.organization_id == organization_id,
        HRCompBudgetPool.is_deleted == False
    ).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Budget pool not found")

    remaining = pool.total_budget_amount - pool.allocated_amount
    return {
        "pool_id": str(pool.id),
        "total_budget_amount": float(pool.total_budget_amount),
        "allocated_amount": float(pool.allocated_amount),
        "remaining_budget": float(remaining),
        "currency": pool.currency,
        "scope_type": pool.scope_type,
    }


def submit_merit_recommendation(
    db: Session,
    organization_id: UUID,
    comp_cycle_id: UUID,
    budget_pool_id: UUID,
    employee_id: UUID,
    manager_id: UUID,
    recommended_increase_amount: Decimal,
    position_id: Optional[UUID] = None,
    recommended_increase_percentage: Optional[Decimal] = None,
    linked_performance_rating: Optional[Decimal] = None,
    justification: Optional[str] = None,
    actor_id: Optional[UUID] = None,
) -> HRMeritRecommendation:
    actor = _get_actor(db, organization_id, actor_id)

    cycle = db.query(HRCompCycle).filter(
        HRCompCycle.id == comp_cycle_id,
        HRCompCycle.organization_id == organization_id,
        HRCompCycle.is_deleted == False
    ).first()
    if not cycle:
        raise HTTPException(status_code=404, detail="Compensation cycle not found")

    pool = db.query(HRCompBudgetPool).filter(
        HRCompBudgetPool.id == budget_pool_id,
        HRCompBudgetPool.organization_id == organization_id,
        HRCompBudgetPool.is_deleted == False
    ).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Budget pool not found")

    emp = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.organization_id == organization_id,
        Employee.is_deleted == False
    ).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    def repo_execution() -> HRMeritRecommendation:
        rec = HRMeritRecommendation(
            organization_id=organization_id,
            comp_cycle_id=comp_cycle_id,
            budget_pool_id=budget_pool_id,
            employee_id=employee_id,
            position_id=position_id,
            manager_id=manager_id,
            recommended_increase_amount=recommended_increase_amount,
            recommended_increase_percentage=recommended_increase_percentage,
            linked_performance_rating=linked_performance_rating,
            status="Submitted",
            justification=justification,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(rec)
        db.flush()
        return rec

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:read",
        entitlement_name="payroll",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="SUBMIT_MERIT_RECOMMENDATION",
        audit_entity_name="HRMeritRecommendation",
        domain_event_fn=lambda res: None,
    )


def list_merit_recommendations(
    db: Session,
    organization_id: UUID,
    comp_cycle_id: Optional[UUID] = None,
    budget_pool_id: Optional[UUID] = None,
    manager_id: Optional[UUID] = None,
    current_user: Optional[Employee] = None,
) -> List[HRMeritRecommendation]:
    query = db.query(HRMeritRecommendation).filter(
        HRMeritRecommendation.organization_id == organization_id,
        HRMeritRecommendation.is_deleted == False
    )
    if current_user:
        query = apply_employee_security_filter(query=query, model_class=HRMeritRecommendation, current_user=current_user)

    if comp_cycle_id:
        query = query.filter(HRMeritRecommendation.comp_cycle_id == comp_cycle_id)
    if budget_pool_id:
        query = query.filter(HRMeritRecommendation.budget_pool_id == budget_pool_id)
    if manager_id:
        query = query.filter(HRMeritRecommendation.manager_id == manager_id)
    return query.all()


def approve_merit_recommendation(
    db: Session,
    organization_id: UUID,
    recommendation_id: UUID,
    allow_over_budget: bool = False,
    actor_id: Optional[UUID] = None,
) -> HRMeritRecommendation:
    actor = _get_actor(db, organization_id, actor_id)

    rec = db.query(HRMeritRecommendation).filter(
        HRMeritRecommendation.id == recommendation_id,
        HRMeritRecommendation.organization_id == organization_id,
        HRMeritRecommendation.is_deleted == False
    ).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Merit recommendation not found")

    pool = db.query(HRCompBudgetPool).filter(
        HRCompBudgetPool.id == rec.budget_pool_id,
        HRCompBudgetPool.organization_id == organization_id,
        HRCompBudgetPool.is_deleted == False
    ).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Budget pool not found")

    new_allocated = pool.allocated_amount + rec.recommended_increase_amount
    if new_allocated > pool.total_budget_amount and not allow_over_budget:
        raise HTTPException(
            status_code=400,
            detail=f"Budget pool allocated amount exceeds total budget ({new_allocated} > {pool.total_budget_amount})"
        )

    def repo_execution() -> HRMeritRecommendation:
        cycle = db.query(HRCompCycle).filter(HRCompCycle.id == rec.comp_cycle_id).first()

        if rec.status != "Approved":
            pool.allocated_amount += rec.recommended_increase_amount

        old_struct = db.query(HRSalaryStructure).filter(
            HRSalaryStructure.employee_id == rec.employee_id,
            HRSalaryStructure.organization_id == organization_id,
            HRSalaryStructure.is_deleted == False
        ).order_by(HRSalaryStructure.created_at.desc()).first()

        current_basic = old_struct.basic if old_struct else Decimal("50000.00")
        current_hra = old_struct.hra if old_struct else Decimal("20000.00")
        current_allowances = old_struct.allowances if old_struct else Decimal("10000.00")
        revised_basic = current_basic + rec.recommended_increase_amount

        # Create new salary structure
        new_struct = HRSalaryStructure(
            organization_id=organization_id,
            employee_id=rec.employee_id,
            basic=revised_basic,
            hra=current_hra,
            allowances=current_allowances,
            effective_date=cycle.effective_date,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(new_struct)
        db.flush()

        revision = HRCompensationRevision(
            organization_id=organization_id,
            employee_id=rec.employee_id,
            effective_date=cycle.effective_date,
            old_structure_id=old_struct.id if old_struct else None,
            new_structure_id=new_struct.id,
            approval_status="Approved",
            approved_by=actor_id,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(revision)
        db.flush()

        rec.compensation_revision_id = revision.id
        rec.status = "Approved"
        rec.updated_by = actor_id
        db.flush()
        return rec

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="payroll:write",
        entitlement_name="payroll",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="APPROVE_MERIT_RECOMMENDATION",
        audit_entity_name="HRMeritRecommendation",
        domain_event_fn=lambda res: None,
    )


def reject_merit_recommendation(
    db: Session,
    organization_id: UUID,
    recommendation_id: UUID,
    justification: Optional[str] = None,
    actor_id: Optional[UUID] = None,
) -> HRMeritRecommendation:
    actor = _get_actor(db, organization_id, actor_id)

    rec = db.query(HRMeritRecommendation).filter(
        HRMeritRecommendation.id == recommendation_id,
        HRMeritRecommendation.organization_id == organization_id,
        HRMeritRecommendation.is_deleted == False
    ).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Merit recommendation not found")

    def repo_execution() -> HRMeritRecommendation:
        pool = db.query(HRCompBudgetPool).filter(HRCompBudgetPool.id == rec.budget_pool_id).first()

        if rec.status == "Approved":
            pool.allocated_amount = max(Decimal("0.00"), pool.allocated_amount - rec.recommended_increase_amount)

        rec.status = "Rejected"
        if justification:
            rec.justification = justification
        rec.updated_by = actor_id
        db.flush()
        return rec

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="payroll:write",
        entitlement_name="payroll",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="REJECT_MERIT_RECOMMENDATION",
        audit_entity_name="HRMeritRecommendation",
        domain_event_fn=lambda res: None,
    )
