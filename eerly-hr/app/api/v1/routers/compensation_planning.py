from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import date
from decimal import Decimal
from fastapi import APIRouter, Depends, Query, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database.session.session import get_db
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.database.models.auth import Employee
from app.services import compensation_planning_service

router = APIRouter(prefix="/compensation", tags=["Compensation Planning"])


class CompCycleCreatePayload(BaseModel):
    cycle_name: str
    period: str
    effective_date: date
    status: str = "Planning"

    model_config = ConfigDict(from_attributes=True)


class BudgetPoolCreatePayload(BaseModel):
    comp_cycle_id: UUID
    scope_type: str  # Organization, Department, JobGrade
    total_budget_amount: Decimal
    currency: str = "USD"
    scope_reference_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class MeritRecommendationPayload(BaseModel):
    comp_cycle_id: UUID
    budget_pool_id: UUID
    employee_id: UUID
    recommended_increase_amount: Decimal
    position_id: Optional[UUID] = None
    recommended_increase_percentage: Optional[Decimal] = None
    linked_performance_rating: Optional[Decimal] = None
    justification: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class CompCycleResponse(BaseModel):
    id: UUID
    organization_id: UUID
    cycle_name: str
    period: str
    status: str
    effective_date: date

    model_config = ConfigDict(from_attributes=True)


class BudgetPoolResponse(BaseModel):
    id: UUID
    organization_id: UUID
    comp_cycle_id: UUID
    scope_type: str
    scope_reference_id: Optional[UUID] = None
    total_budget_amount: Decimal
    currency: str
    allocated_amount: Decimal

    model_config = ConfigDict(from_attributes=True)


class MeritRecommendationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    comp_cycle_id: UUID
    budget_pool_id: UUID
    employee_id: UUID
    position_id: Optional[UUID] = None
    manager_id: UUID
    recommended_increase_amount: Decimal
    recommended_increase_percentage: Optional[Decimal] = None
    linked_performance_rating: Optional[Decimal] = None
    status: str
    justification: Optional[str] = None
    compensation_revision_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


@router.post("/cycles", response_model=CompCycleResponse, status_code=status.HTTP_201_CREATED)
def create_comp_cycle(
    payload: CompCycleCreatePayload,
    current_user: Employee = Depends(PermissionRequired("payroll:write")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.create_comp_cycle(
        db=db,
        organization_id=current_user.organization_id,
        cycle_name=payload.cycle_name,
        period=payload.period,
        effective_date=payload.effective_date,
        status=payload.status,
        actor_id=current_user.id,
    )


@router.get("/cycles", response_model=List[CompCycleResponse])
def list_comp_cycles(
    current_user: Employee = Depends(PermissionRequired("payroll:read")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.list_comp_cycles(
        db=db,
        organization_id=current_user.organization_id
    )


@router.get("/cycles/{cycle_id}", response_model=CompCycleResponse)
def get_comp_cycle(
    cycle_id: UUID,
    current_user: Employee = Depends(PermissionRequired("payroll:read")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.get_comp_cycle(
        db=db,
        organization_id=current_user.organization_id,
        cycle_id=cycle_id,
    )


@router.post("/budget-pools", response_model=BudgetPoolResponse, status_code=status.HTTP_201_CREATED)
def create_budget_pool(
    payload: BudgetPoolCreatePayload,
    current_user: Employee = Depends(PermissionRequired("payroll:write")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.create_budget_pool(
        db=db,
        organization_id=current_user.organization_id,
        comp_cycle_id=payload.comp_cycle_id,
        scope_type=payload.scope_type,
        total_budget_amount=payload.total_budget_amount,
        currency=payload.currency,
        scope_reference_id=payload.scope_reference_id,
        actor_id=current_user.id,
    )


@router.get("/budget-pools", response_model=List[BudgetPoolResponse])
def list_budget_pools(
    comp_cycle_id: Optional[UUID] = Query(None),
    current_user: Employee = Depends(PermissionRequired("payroll:read")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.list_budget_pools(
        db=db,
        organization_id=current_user.organization_id,
        comp_cycle_id=comp_cycle_id,
    )


@router.get("/budget-pools/{pool_id}/remaining")
def get_remaining_budget_pool(
    pool_id: UUID,
    current_user: Employee = Depends(PermissionRequired("payroll:read")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.get_remaining_budget_pool(
        db=db,
        organization_id=current_user.organization_id,
        pool_id=pool_id,
    )


@router.post("/merit-recommendations", response_model=MeritRecommendationResponse, status_code=status.HTTP_201_CREATED)
def submit_merit_recommendation(
    payload: MeritRecommendationPayload,
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.submit_merit_recommendation(
        db=db,
        organization_id=current_user.organization_id,
        comp_cycle_id=payload.comp_cycle_id,
        budget_pool_id=payload.budget_pool_id,
        employee_id=payload.employee_id,
        manager_id=current_user.id,
        recommended_increase_amount=payload.recommended_increase_amount,
        position_id=payload.position_id,
        recommended_increase_percentage=payload.recommended_increase_percentage,
        linked_performance_rating=payload.linked_performance_rating,
        justification=payload.justification,
        actor_id=current_user.id,
    )


@router.get("/merit-recommendations", response_model=List[MeritRecommendationResponse])
def list_merit_recommendations(
    comp_cycle_id: Optional[UUID] = Query(None),
    budget_pool_id: Optional[UUID] = Query(None),
    manager_id: Optional[UUID] = Query(None),
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.list_merit_recommendations(
        db=db,
        organization_id=current_user.organization_id,
        comp_cycle_id=comp_cycle_id,
        budget_pool_id=budget_pool_id,
        manager_id=manager_id,
        current_user=current_user,
    )


@router.post("/merit-recommendations/{recommendation_id}/approve", response_model=MeritRecommendationResponse)
def approve_merit_recommendation(
    recommendation_id: UUID,
    allow_over_budget: bool = Query(False),
    current_user: Employee = Depends(PermissionRequired("payroll:write")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.approve_merit_recommendation(
        db=db,
        organization_id=current_user.organization_id,
        recommendation_id=recommendation_id,
        allow_over_budget=allow_over_budget,
        actor_id=current_user.id,
    )


@router.post("/merit-recommendations/{recommendation_id}/reject", response_model=MeritRecommendationResponse)
def reject_merit_recommendation(
    recommendation_id: UUID,
    justification: Optional[str] = Query(None),
    current_user: Employee = Depends(PermissionRequired("payroll:write")),
    db: Session = Depends(get_db)
):
    return compensation_planning_service.reject_merit_recommendation(
        db=db,
        organization_id=current_user.organization_id,
        recommendation_id=recommendation_id,
        justification=justification,
        actor_id=current_user.id,
    )
