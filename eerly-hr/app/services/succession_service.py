from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from uuid import UUID
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.database.models.position import HRPosition
from app.database.models.succession import HRSuccessionPool, HRSuccessorCandidate, HRSuccessionReview
from app.database.models.auth import Employee
from app.database.models.talent import HRGoal, Training, Performance, HRReviewInstance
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


def compute_9_box_cell(performance_level: str, potential_rating: str) -> str:
    """Computes the 9-box talent grid cell based on Performance Level (High, Medium, Low)
    and Potential Rating (High, Medium, Low).
    """
    matrix = {
        ("High", "High"): "Star",
        ("High", "Medium"): "High Performer",
        ("High", "Low"): "Solid Performer",
        ("Medium", "High"): "High Potential",
        ("Medium", "Medium"): "Core Player",
        ("Medium", "Low"): "Effective",
        ("Low", "High"): "Enigma",
        ("Low", "Medium"): "Dilemma",
        ("Low", "Low"): "Underperformer",
    }
    perf = performance_level if performance_level in ["High", "Medium", "Low"] else "Medium"
    pot = potential_rating if potential_rating in ["High", "Medium", "Low"] else "Medium"
    return matrix.get((perf, pot), "Core Player")


def get_employee_performance_level(db: Session, organization_id: UUID, employee_id: UUID) -> str:
    """Helper to derive High / Medium / Low performance level from latest review rating."""
    review = db.query(HRReviewInstance).filter(
        HRReviewInstance.employee_id == employee_id,
        HRReviewInstance.organization_id == organization_id,
        HRReviewInstance.is_deleted == False,
        HRReviewInstance.final_rating.isnot(None)
    ).order_by(HRReviewInstance.created_at.desc()).first()

    rating = None
    if review and review.final_rating is not None:
        rating = float(review.final_rating)
    else:
        perf = db.query(Performance).filter(
            Performance.employee_id == employee_id,
            Performance.organization_id == organization_id,
            Performance.is_deleted == False
        ).order_by(Performance.created_at.desc()).first()
        if perf and perf.score is not None:
            rating = float(perf.score)

    if rating is None:
        return "Medium"
    if rating >= 4.0:
        return "High"
    elif rating >= 3.0:
        return "Medium"
    else:
        return "Low"


def toggle_position_criticality(
    db: Session,
    organization_id: UUID,
    position_id: UUID,
    is_critical: bool,
    actor_id: Optional[UUID] = None,
) -> HRPosition:
    actor = _get_actor(db, organization_id, actor_id)

    pos = db.query(HRPosition).filter(
        HRPosition.id == position_id,
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")

    def repo_execution() -> HRPosition:
        pos.is_critical = is_critical
        pos.updated_by = actor_id
        db.flush()
        return pos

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
        audit_action="TOGGLE_POSITION_CRITICALITY",
        audit_entity_name="HRPosition",
        domain_event_fn=lambda res: None,
    )


def create_succession_pool(
    db: Session,
    organization_id: UUID,
    position_id: UUID,
    actor_id: Optional[UUID] = None,
) -> HRSuccessionPool:
    actor = _get_actor(db, organization_id, actor_id)

    pos = db.query(HRPosition).filter(
        HRPosition.id == position_id,
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")

    if not pos.is_critical:
        raise HTTPException(
            status_code=400,
            detail="Succession pools can only be created for critical positions. Please mark position as critical first."
        )

    existing = db.query(HRSuccessionPool).filter(
        HRSuccessionPool.position_id == position_id,
        HRSuccessionPool.organization_id == organization_id,
        HRSuccessionPool.is_deleted == False
    ).first()
    if existing:
        return existing

    def repo_execution() -> HRSuccessionPool:
        pool = HRSuccessionPool(
            organization_id=organization_id,
            position_id=position_id,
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
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="CREATE_SUCCESSION_POOL",
        audit_entity_name="HRSuccessionPool",
        domain_event_fn=lambda res: None,
    )


def list_succession_pools(
    db: Session,
    organization_id: UUID,
    current_user: Employee,
) -> List[HRSuccessionPool]:
    query = db.query(HRSuccessionPool).filter(
        HRSuccessionPool.organization_id == organization_id,
        HRSuccessionPool.is_deleted == False
    )
    query = apply_employee_security_filter(query=query, model_class=HRSuccessionPool, current_user=current_user)
    return query.all()


def get_succession_pool(
    db: Session,
    organization_id: UUID,
    pool_id: UUID,
    current_user: Employee,
) -> HRSuccessionPool:
    query = db.query(HRSuccessionPool).filter(
        HRSuccessionPool.id == pool_id,
        HRSuccessionPool.organization_id == organization_id,
        HRSuccessionPool.is_deleted == False
    )
    query = apply_employee_security_filter(query=query, model_class=HRSuccessionPool, current_user=current_user)
    pool = query.first()
    if not pool:
        raise HTTPException(status_code=404, detail="Succession pool not found")
    return pool


def delete_succession_pool(
    db: Session,
    organization_id: UUID,
    pool_id: UUID,
    actor_id: Optional[UUID] = None,
) -> bool:
    actor = _get_actor(db, organization_id, actor_id)

    pool = db.query(HRSuccessionPool).filter(
        HRSuccessionPool.id == pool_id,
        HRSuccessionPool.organization_id == organization_id,
        HRSuccessionPool.is_deleted == False
    ).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Succession pool not found")

    def repo_execution() -> bool:
        pool.is_deleted = True
        pool.updated_by = actor_id
        db.flush()
        return True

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
        audit_action="DELETE_SUCCESSION_POOL",
        audit_entity_name="HRSuccessionPool",
        domain_event_fn=lambda res: None,
    )


def add_successor_candidate(
    db: Session,
    organization_id: UUID,
    pool_id: UUID,
    employee_id: UUID,
    readiness_rating: str,
    potential_rating: str,
    rationale_notes: Optional[str] = None,
    development_plan_type: Optional[str] = None,
    development_plan_reference_id: Optional[UUID] = None,
    actor_id: Optional[UUID] = None,
) -> HRSuccessorCandidate:
    actor = _get_actor(db, organization_id, actor_id)

    pool = db.query(HRSuccessionPool).filter(
        HRSuccessionPool.id == pool_id,
        HRSuccessionPool.organization_id == organization_id,
        HRSuccessionPool.is_deleted == False
    ).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Succession pool not found")

    emp = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.organization_id == organization_id,
        Employee.is_deleted == False
    ).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    if development_plan_reference_id and development_plan_type:
        if development_plan_type == "Goal":
            goal = db.query(HRGoal).filter(
                HRGoal.id == development_plan_reference_id,
                HRGoal.organization_id == organization_id,
                HRGoal.is_deleted == False
            ).first()
            if not goal:
                raise HTTPException(status_code=404, detail="Development plan HRGoal reference not found")
        elif development_plan_type == "Training":
            tr = db.query(Training).filter(
                Training.id == development_plan_reference_id,
                Training.organization_id == organization_id,
                Training.is_deleted == False
            ).first()
            if not tr:
                raise HTTPException(status_code=404, detail="Development plan Training reference not found")

    def repo_execution() -> HRSuccessorCandidate:
        candidate = HRSuccessorCandidate(
            organization_id=organization_id,
            pool_id=pool_id,
            employee_id=employee_id,
            readiness_rating=readiness_rating,
            potential_rating=potential_rating,
            rationale_notes=rationale_notes,
            development_plan_type=development_plan_type,
            development_plan_reference_id=development_plan_reference_id,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(candidate)
        db.flush()
        return candidate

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
        audit_action="ADD_SUCCESSOR_CANDIDATE",
        audit_entity_name="HRSuccessorCandidate",
        domain_event_fn=lambda res: None,
    )


def update_successor_candidate(
    db: Session,
    organization_id: UUID,
    candidate_id: UUID,
    readiness_rating: Optional[str] = None,
    potential_rating: Optional[str] = None,
    rationale_notes: Optional[str] = None,
    development_plan_type: Optional[str] = None,
    development_plan_reference_id: Optional[UUID] = None,
    actor_id: Optional[UUID] = None,
) -> HRSuccessorCandidate:
    actor = _get_actor(db, organization_id, actor_id)

    candidate = db.query(HRSuccessorCandidate).filter(
        HRSuccessorCandidate.id == candidate_id,
        HRSuccessorCandidate.organization_id == organization_id,
        HRSuccessorCandidate.is_deleted == False
    ).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Successor candidate not found")

    if development_plan_reference_id and development_plan_type:
        if development_plan_type == "Goal":
            goal = db.query(HRGoal).filter(
                HRGoal.id == development_plan_reference_id,
                HRGoal.organization_id == organization_id,
                HRGoal.is_deleted == False
            ).first()
            if not goal:
                raise HTTPException(status_code=404, detail="Development plan HRGoal reference not found")
        elif development_plan_type == "Training":
            tr = db.query(Training).filter(
                Training.id == development_plan_reference_id,
                Training.organization_id == organization_id,
                Training.is_deleted == False
            ).first()
            if not tr:
                raise HTTPException(status_code=404, detail="Development plan Training reference not found")

    def repo_execution() -> HRSuccessorCandidate:
        if readiness_rating:
            candidate.readiness_rating = readiness_rating
        if potential_rating:
            candidate.potential_rating = potential_rating
        if rationale_notes is not None:
            candidate.rationale_notes = rationale_notes
        if development_plan_type is not None:
            candidate.development_plan_type = development_plan_type
        if development_plan_reference_id is not None:
            candidate.development_plan_reference_id = development_plan_reference_id
        candidate.updated_by = actor_id
        db.flush()
        return candidate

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
        audit_action="UPDATE_SUCCESSOR_CANDIDATE",
        audit_entity_name="HRSuccessorCandidate",
        domain_event_fn=lambda res: None,
    )


def delete_successor_candidate(
    db: Session,
    organization_id: UUID,
    candidate_id: UUID,
    actor_id: Optional[UUID] = None,
) -> bool:
    actor = _get_actor(db, organization_id, actor_id)

    candidate = db.query(HRSuccessorCandidate).filter(
        HRSuccessorCandidate.id == candidate_id,
        HRSuccessorCandidate.organization_id == organization_id,
        HRSuccessorCandidate.is_deleted == False
    ).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Successor candidate not found")

    def repo_execution() -> bool:
        candidate.is_deleted = True
        candidate.updated_by = actor_id
        db.flush()
        return True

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
        audit_action="DELETE_SUCCESSOR_CANDIDATE",
        audit_entity_name="HRSuccessorCandidate",
        domain_event_fn=lambda res: None,
    )


def record_succession_review(
    db: Session,
    organization_id: UUID,
    pool_id: UUID,
    changes_summary: str,
    actor_id: Optional[UUID] = None,
) -> HRSuccessionReview:
    actor = _get_actor(db, organization_id, actor_id)

    pool = db.query(HRSuccessionPool).filter(
        HRSuccessionPool.id == pool_id,
        HRSuccessionPool.organization_id == organization_id,
        HRSuccessionPool.is_deleted == False
    ).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Succession pool not found")

    now = datetime.now(timezone.utc)

    def repo_execution() -> HRSuccessionReview:
        review = HRSuccessionReview(
            organization_id=organization_id,
            pool_id=pool_id,
            reviewed_by=actor_id,
            reviewed_at=now,
            changes_summary=changes_summary,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(review)

        pool.last_reviewed_at = now
        pool.updated_by = actor_id
        db.flush()
        return review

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
        audit_action="RECORD_SUCCESSION_REVIEW",
        audit_entity_name="HRSuccessionReview",
        domain_event_fn=lambda res: None,
    )


def list_succession_reviews(
    db: Session,
    organization_id: UUID,
    pool_id: UUID,
    current_user: Employee,
) -> List[HRSuccessionReview]:
    query = db.query(HRSuccessionReview).filter(
        HRSuccessionReview.pool_id == pool_id,
        HRSuccessionReview.organization_id == organization_id,
        HRSuccessionReview.is_deleted == False
    )
    query = apply_employee_security_filter(query=query, model_class=HRSuccessionReview, current_user=current_user)
    return query.order_by(HRSuccessionReview.reviewed_at.desc()).all()


def get_bench_strength_report(
    db: Session,
    organization_id: UUID,
    current_user: Employee,
) -> List[Dict[str, Any]]:
    # Query critical positions for this organization
    positions = db.query(HRPosition).filter(
        HRPosition.organization_id == organization_id,
        HRPosition.is_critical == True,
        HRPosition.is_deleted == False
    ).all()

    report = []
    for pos in positions:
        pool = db.query(HRSuccessionPool).filter(
            HRSuccessionPool.position_id == pos.id,
            HRSuccessionPool.organization_id == organization_id,
            HRSuccessionPool.is_deleted == False
        ).first()

        ready_now_count = 0
        ready_1_2_years_count = 0
        ready_3_plus_years_count = 0
        not_ready_count = 0
        total_candidates = 0

        if pool:
            candidates = db.query(HRSuccessorCandidate).filter(
                HRSuccessorCandidate.pool_id == pool.id,
                HRSuccessorCandidate.organization_id == organization_id,
                HRSuccessorCandidate.is_deleted == False
            ).all()

            total_candidates = len(candidates)
            for cand in candidates:
                if cand.readiness_rating == "Ready Now":
                    ready_now_count += 1
                elif cand.readiness_rating == "Ready in 1-2 Years":
                    ready_1_2_years_count += 1
                elif cand.readiness_rating == "Ready in 3+ Years":
                    ready_3_plus_years_count += 1
                else:
                    not_ready_count += 1

        report.append({
            "position_id": str(pos.id),
            "position_title": pos.title,
            "department_id": str(pos.department_id),
            "pool_id": str(pool.id) if pool else None,
            "total_candidates": total_candidates,
            "ready_now_count": ready_now_count,
            "ready_1_2_years_count": ready_1_2_years_count,
            "ready_3_plus_years_count": ready_3_plus_years_count,
            "not_ready_count": not_ready_count,
            "at_risk": (ready_now_count == 0),
        })

    return report
