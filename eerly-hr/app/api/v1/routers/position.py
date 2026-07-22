from typing import List, Optional
from uuid import UUID
from datetime import date
from fastapi import APIRouter, Depends, Query, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database.session.session import get_db
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.database.models.auth import Employee
from app.services import position_service

router = APIRouter(prefix="/positions", tags=["Positions"])


class PositionCreatePayload(BaseModel):
    title: str
    department_id: UUID
    cost_center: str
    budgeted_headcount: int = 1
    legal_entity_id: Optional[UUID] = None
    job_grade_id: Optional[UUID] = None
    reports_to_position_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class PositionUpdatePayload(BaseModel):
    title: Optional[str] = None
    cost_center: Optional[str] = None
    budgeted_headcount: Optional[int] = None
    status: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class PositionAssignPayload(BaseModel):
    employee_id: UUID
    assigned_from: Optional[date] = None

    model_config = ConfigDict(from_attributes=True)


class PositionResponse(BaseModel):
    id: UUID
    organization_id: UUID
    legal_entity_id: Optional[UUID] = None
    title: str
    department_id: UUID
    job_grade_id: Optional[UUID] = None
    reports_to_position_id: Optional[UUID] = None
    cost_center: str
    budgeted_headcount: int
    status: str

    model_config = ConfigDict(from_attributes=True)


class PositionAssignmentResponse(BaseModel):
    id: UUID
    organization_id: UUID
    position_id: UUID
    employee_id: UUID
    assigned_from: date
    assigned_to: Optional[date] = None

    model_config = ConfigDict(from_attributes=True)


@router.post("", response_model=PositionResponse, status_code=status.HTTP_201_CREATED)
def create_position(
    payload: PositionCreatePayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return position_service.create_position(
        db=db,
        organization_id=current_user.organization_id,
        title=payload.title,
        department_id=payload.department_id,
        cost_center=payload.cost_center,
        budgeted_headcount=payload.budgeted_headcount,
        legal_entity_id=payload.legal_entity_id,
        job_grade_id=payload.job_grade_id,
        reports_to_position_id=payload.reports_to_position_id,
        actor_id=current_user.id,
    )


@router.get("", response_model=List[PositionResponse])
def list_positions(
    department_id: Optional[UUID] = Query(None),
    status: Optional[str] = Query(None),
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return position_service.list_positions(
        db=db,
        organization_id=current_user.organization_id,
        department_id=department_id,
        status=status,
    )


@router.get("/vacant", response_model=List[PositionResponse])
def list_vacant_positions(
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return position_service.list_vacant_positions(
        db=db,
        organization_id=current_user.organization_id
    )


@router.get("/{position_id}", response_model=PositionResponse)
def get_position(
    position_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return position_service.get_position(
        db=db,
        organization_id=current_user.organization_id,
        position_id=position_id,
    )


@router.put("/{position_id}", response_model=PositionResponse)
def update_position(
    position_id: UUID,
    payload: PositionUpdatePayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return position_service.update_position(
        db=db,
        organization_id=current_user.organization_id,
        position_id=position_id,
        title=payload.title,
        cost_center=payload.cost_center,
        budgeted_headcount=payload.budgeted_headcount,
        status=payload.status,
        actor_id=current_user.id,
    )


@router.delete("/{position_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_position(
    position_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    position_service.delete_position(
        db=db,
        organization_id=current_user.organization_id,
        position_id=position_id,
        actor_id=current_user.id,
    )


@router.post("/{position_id}/assignments", response_model=PositionAssignmentResponse)
def assign_employee_to_position(
    position_id: UUID,
    payload: PositionAssignPayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return position_service.assign_employee_to_position(
        db=db,
        organization_id=current_user.organization_id,
        position_id=position_id,
        employee_id=payload.employee_id,
        assigned_from=payload.assigned_from,
        actor_id=current_user.id,
    )


@router.get("/{position_id}/assignments", response_model=List[PositionAssignmentResponse])
def get_position_assignments(
    position_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return position_service.get_position_assignments(
        db=db,
        organization_id=current_user.organization_id,
        position_id=position_id,
    )


@router.post("/{position_id}/vacate", status_code=status.HTTP_200_OK)
def vacate_position(
    position_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    position_service.vacate_position(
        db=db,
        organization_id=current_user.organization_id,
        position_id=position_id,
        actor_id=current_user.id,
    )
    return {"message": "Position vacated successfully"}
