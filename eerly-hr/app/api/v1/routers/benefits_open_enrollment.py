from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import date, datetime
from fastapi import APIRouter, Depends, Query, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database.session.session import get_db
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.database.models.auth import Employee
from app.services import open_enrollment_service

router = APIRouter(prefix="/benefits", tags=["Benefits & Open Enrollment"])


class LifeEventReportPayload(BaseModel):
    employee_id: UUID
    event_type: str  # Marriage, Childbirth, Divorce, Loss of Other Coverage
    event_date: date

    model_config = ConfigDict(from_attributes=True)


class LifeEventResponse(BaseModel):
    id: UUID
    organization_id: UUID
    employee_id: UUID
    event_type: str
    event_date: date
    reported_at: datetime
    special_window_end: date
    status: str

    model_config = ConfigDict(from_attributes=True)


class BenefitEnrollPayload(BaseModel):
    employee_id: UUID
    plan_id: UUID
    dependents: Optional[List[Dict[str, Any]]] = None

    model_config = ConfigDict(from_attributes=True)


class BenefitEnrollmentResponse(BaseModel):
    id: UUID
    organization_id: UUID
    employee_id: UUID
    plan_id: UUID
    enrolled_at: datetime
    dependents: Optional[List[Dict[str, Any]]] = None
    status: str
    triggered_by: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


@router.post("/life-events", response_model=LifeEventResponse, status_code=status.HTTP_201_CREATED)
def report_life_event(
    payload: LifeEventReportPayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return open_enrollment_service.report_life_event(
        db=db,
        organization_id=current_user.organization_id,
        employee_id=payload.employee_id,
        event_type=payload.event_type,
        event_date=payload.event_date,
        actor_id=current_user.id,
    )


@router.post("/enroll", response_model=BenefitEnrollmentResponse, status_code=status.HTTP_200_OK)
def enroll_in_benefit_plan(
    payload: BenefitEnrollPayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return open_enrollment_service.enroll_in_benefit_plan(
        db=db,
        organization_id=current_user.organization_id,
        employee_id=payload.employee_id,
        plan_id=payload.plan_id,
        dependents=payload.dependents,
        actor_id=current_user.id,
    )
