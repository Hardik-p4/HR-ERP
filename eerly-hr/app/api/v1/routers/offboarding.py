from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.database.session.session import get_db
from app.services.stubs import (
    hr_offboarding_template_service,
    hr_offboarding_instance_service,
    hr_exit_interview_service,
)

router = APIRouter(tags=["Offboarding Management"])

def get_user_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User organization context missing"
        )
    return user.organization_id

# ----------------- OFFBOARDING TEMPLATES (Admin/HR Only) -----------------

@router.post("/offboarding/templates", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("offboarding:template_write")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def create_template(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_offboarding_template_service.create(org_id, data, current_user.id)


@router.get("/offboarding/templates", dependencies=[Depends(PermissionRequired("offboarding:template_read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def list_templates(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_offboarding_template_service.list(org_id, query)


@router.get("/offboarding/templates/{template_id}", dependencies=[Depends(PermissionRequired("offboarding:template_read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def get_template(template_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_offboarding_template_service.get_by_id(template_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return res


@router.put("/offboarding/templates/{template_id}", dependencies=[Depends(PermissionRequired("offboarding:template_write")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def update_template(template_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_offboarding_template_service.update(template_id, org_id, data, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return res


@router.delete("/offboarding/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(PermissionRequired("offboarding:template_write")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def delete_template(template_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    hr_offboarding_template_service.delete(template_id, org_id, current_user.id)


# ----------------- OFFBOARDING INSTANCES (Admin/HR Only) -----------------

@router.post("/offboarding/instances", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("offboarding:create")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def initiate_offboarding(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_offboarding_instance_service.initiate_offboarding(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/offboarding/instances", dependencies=[Depends(PermissionRequired("offboarding:read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def list_offboarding_instances(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_offboarding_instance_service.list(org_id, query)


@router.get("/offboarding/instances/{instance_id}", dependencies=[Depends(PermissionRequired("offboarding:read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def get_offboarding_instance(instance_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_offboarding_instance_service.get_by_id(instance_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offboarding instance not found")
    return res


@router.patch("/offboarding/instances/{instance_id}/tasks/{task_id}", dependencies=[Depends(PermissionRequired("offboarding:update")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def update_offboarding_task(instance_id: UUID, task_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_offboarding_instance_service.update_task(instance_id, task_id, org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ----------------- EXIT INTERVIEWS (Confidential / Interviewer & Admin Only) -----------------

@router.post("/offboarding/instances/{instance_id}/exit-interview", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("exit_interview:create")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def conduct_exit_interview(instance_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    data["offboarding_instance_id"] = str(instance_id)
    try:
        return hr_exit_interview_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/offboarding/instances/{instance_id}/exit-interview", dependencies=[Depends(PermissionRequired("exit_interview:read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def get_exit_interview(instance_id: UUID, current_user: Employee = Depends(get_current_user), db: Session = Depends(get_db)):
    org_id = get_user_org_id(current_user)
    
    # We query the exit interview by offboarding_instance_id
    from app.database.models.onboarding_offboarding import HRExitInterview
    from app.security.context import apply_employee_security_filter
    
    query = db.query(HRExitInterview).filter(
        HRExitInterview.offboarding_instance_id == instance_id,
        HRExitInterview.organization_id == org_id,
        HRExitInterview.is_deleted == False
    )
    query = apply_employee_security_filter(query, HRExitInterview, current_user)
    interview = query.first()
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exit interview not found")
    
    return hr_exit_interview_service._to_dict(interview)
