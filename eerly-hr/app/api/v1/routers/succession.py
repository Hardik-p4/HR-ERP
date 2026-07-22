from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, Query, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database.session.session import get_db
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.database.models.auth import Employee
from app.services import succession_service

router = APIRouter(prefix="/succession", tags=["Succession Planning"])


class ToggleCriticalityPayload(BaseModel):
    is_critical: bool

    model_config = ConfigDict(from_attributes=True)


class SuccessionPoolCreatePayload(BaseModel):
    position_id: UUID

    model_config = ConfigDict(from_attributes=True)


class SuccessorCandidatePayload(BaseModel):
    employee_id: UUID
    readiness_rating: str  # Ready Now, Ready in 1-2 Years, Ready in 3+ Years, Not Ready
    potential_rating: str  # Low, Medium, High
    rationale_notes: Optional[str] = None
    development_plan_type: Optional[str] = None  # Goal, Training
    development_plan_reference_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class SuccessorCandidateUpdatePayload(BaseModel):
    readiness_rating: Optional[str] = None
    potential_rating: Optional[str] = None
    rationale_notes: Optional[str] = None
    development_plan_type: Optional[str] = None
    development_plan_reference_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class SuccessionReviewPayload(BaseModel):
    changes_summary: str

    model_config = ConfigDict(from_attributes=True)


class SuccessorCandidateResponse(BaseModel):
    id: UUID
    organization_id: UUID
    pool_id: UUID
    employee_id: UUID
    readiness_rating: str
    potential_rating: str
    nine_box_cell: Optional[str] = None
    rationale_notes: Optional[str] = None
    development_plan_type: Optional[str] = None
    development_plan_reference_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class SuccessionPoolResponse(BaseModel):
    id: UUID
    organization_id: UUID
    position_id: UUID
    last_reviewed_at: Optional[datetime] = None
    candidates: List[SuccessorCandidateResponse] = []

    model_config = ConfigDict(from_attributes=True)


class SuccessionReviewResponse(BaseModel):
    id: UUID
    organization_id: UUID
    pool_id: UUID
    reviewed_by: Optional[UUID] = None
    reviewed_at: datetime
    changes_summary: str

    model_config = ConfigDict(from_attributes=True)


@router.put("/positions/{position_id}/critical", status_code=status.HTTP_200_OK)
def toggle_position_criticality(
    position_id: UUID,
    payload: ToggleCriticalityPayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    pos = succession_service.toggle_position_criticality(
        db=db,
        organization_id=current_user.organization_id,
        position_id=position_id,
        is_critical=payload.is_critical,
        actor_id=current_user.id,
    )
    return {"message": "Position criticality updated", "position_id": str(pos.id), "is_critical": pos.is_critical}


@router.post("/pools", response_model=SuccessionPoolResponse, status_code=status.HTTP_201_CREATED)
def create_succession_pool(
    payload: SuccessionPoolCreatePayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return succession_service.create_succession_pool(
        db=db,
        organization_id=current_user.organization_id,
        position_id=payload.position_id,
        actor_id=current_user.id,
    )


@router.get("/pools", response_model=List[SuccessionPoolResponse])
def list_succession_pools(
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    pools = succession_service.list_succession_pools(
        db=db,
        organization_id=current_user.organization_id,
        current_user=current_user,
    )
    res = []
    for p in pools:
        cand_responses = []
        for c in p.candidates:
            if not c.is_deleted:
                perf_level = succession_service.get_employee_performance_level(db, current_user.organization_id, c.employee_id)
                nine_box = succession_service.compute_9_box_cell(perf_level, c.potential_rating)
                cand_responses.append(SuccessorCandidateResponse(
                    id=c.id,
                    organization_id=c.organization_id,
                    pool_id=c.pool_id,
                    employee_id=c.employee_id,
                    readiness_rating=c.readiness_rating,
                    potential_rating=c.potential_rating,
                    nine_box_cell=nine_box,
                    rationale_notes=c.rationale_notes,
                    development_plan_type=c.development_plan_type,
                    development_plan_reference_id=c.development_plan_reference_id,
                ))
        res.append(SuccessionPoolResponse(
            id=p.id,
            organization_id=p.organization_id,
            position_id=p.position_id,
            last_reviewed_at=p.last_reviewed_at,
            candidates=cand_responses,
        ))
    return res


@router.get("/pools/{pool_id}", response_model=SuccessionPoolResponse)
def get_succession_pool(
    pool_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    pool = succession_service.get_succession_pool(
        db=db,
        organization_id=current_user.organization_id,
        pool_id=pool_id,
        current_user=current_user,
    )
    cand_responses = []
    for c in pool.candidates:
        if not c.is_deleted:
            perf_level = succession_service.get_employee_performance_level(db, current_user.organization_id, c.employee_id)
            nine_box = succession_service.compute_9_box_cell(perf_level, c.potential_rating)
            cand_responses.append(SuccessorCandidateResponse(
                id=c.id,
                organization_id=c.organization_id,
                pool_id=c.pool_id,
                employee_id=c.employee_id,
                readiness_rating=c.readiness_rating,
                potential_rating=c.potential_rating,
                nine_box_cell=nine_box,
                rationale_notes=c.rationale_notes,
                development_plan_type=c.development_plan_type,
                development_plan_reference_id=c.development_plan_reference_id,
            ))
    return SuccessionPoolResponse(
        id=pool.id,
        organization_id=pool.organization_id,
        position_id=pool.position_id,
        last_reviewed_at=pool.last_reviewed_at,
        candidates=cand_responses,
    )


@router.delete("/pools/{pool_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_succession_pool(
    pool_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    succession_service.delete_succession_pool(
        db=db,
        organization_id=current_user.organization_id,
        pool_id=pool_id,
        actor_id=current_user.id,
    )


@router.post("/pools/{pool_id}/candidates", response_model=SuccessorCandidateResponse, status_code=status.HTTP_201_CREATED)
def add_successor_candidate(
    pool_id: UUID,
    payload: SuccessorCandidatePayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    cand = succession_service.add_successor_candidate(
        db=db,
        organization_id=current_user.organization_id,
        pool_id=pool_id,
        employee_id=payload.employee_id,
        readiness_rating=payload.readiness_rating,
        potential_rating=payload.potential_rating,
        rationale_notes=payload.rationale_notes,
        development_plan_type=payload.development_plan_type,
        development_plan_reference_id=payload.development_plan_reference_id,
        actor_id=current_user.id,
    )
    perf_level = succession_service.get_employee_performance_level(db, current_user.organization_id, cand.employee_id)
    nine_box = succession_service.compute_9_box_cell(perf_level, cand.potential_rating)
    return SuccessorCandidateResponse(
        id=cand.id,
        organization_id=cand.organization_id,
        pool_id=cand.pool_id,
        employee_id=cand.employee_id,
        readiness_rating=cand.readiness_rating,
        potential_rating=cand.potential_rating,
        nine_box_cell=nine_box,
        rationale_notes=cand.rationale_notes,
        development_plan_type=cand.development_plan_type,
        development_plan_reference_id=cand.development_plan_reference_id,
    )


@router.put("/candidates/{candidate_id}", response_model=SuccessorCandidateResponse)
def update_successor_candidate(
    candidate_id: UUID,
    payload: SuccessorCandidateUpdatePayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    cand = succession_service.update_successor_candidate(
        db=db,
        organization_id=current_user.organization_id,
        candidate_id=candidate_id,
        readiness_rating=payload.readiness_rating,
        potential_rating=payload.potential_rating,
        rationale_notes=payload.rationale_notes,
        development_plan_type=payload.development_plan_type,
        development_plan_reference_id=payload.development_plan_reference_id,
        actor_id=current_user.id,
    )
    perf_level = succession_service.get_employee_performance_level(db, current_user.organization_id, cand.employee_id)
    nine_box = succession_service.compute_9_box_cell(perf_level, cand.potential_rating)
    return SuccessorCandidateResponse(
        id=cand.id,
        organization_id=cand.organization_id,
        pool_id=cand.pool_id,
        employee_id=cand.employee_id,
        readiness_rating=cand.readiness_rating,
        potential_rating=cand.potential_rating,
        nine_box_cell=nine_box,
        rationale_notes=cand.rationale_notes,
        development_plan_type=cand.development_plan_type,
        development_plan_reference_id=cand.development_plan_reference_id,
    )


@router.delete("/candidates/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_successor_candidate(
    candidate_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    succession_service.delete_successor_candidate(
        db=db,
        organization_id=current_user.organization_id,
        candidate_id=candidate_id,
        actor_id=current_user.id,
    )


@router.post("/pools/{pool_id}/reviews", response_model=SuccessionReviewResponse, status_code=status.HTTP_201_CREATED)
def record_succession_review(
    pool_id: UUID,
    payload: SuccessionReviewPayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return succession_service.record_succession_review(
        db=db,
        organization_id=current_user.organization_id,
        pool_id=pool_id,
        changes_summary=payload.changes_summary,
        actor_id=current_user.id,
    )


@router.get("/pools/{pool_id}/reviews", response_model=List[SuccessionReviewResponse])
def list_succession_reviews(
    pool_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return succession_service.list_succession_reviews(
        db=db,
        organization_id=current_user.organization_id,
        pool_id=pool_id,
        current_user=current_user,
    )


@router.get("/reports/bench-strength")
def get_bench_strength_report(
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    is_admin = any(role.name in ["Administrator", "HR", "Finance"] for role in current_user.roles) or current_user.has_permission("employee:view_all")
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admin/HR only")

    return succession_service.get_bench_strength_report(
        db=db,
        organization_id=current_user.organization_id,
        current_user=current_user,
    )
