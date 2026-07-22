from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List, Optional
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_onboarding_template_service,
    hr_onboarding_instance_service,
)

router = APIRouter(tags=["Onboarding Management"])

def get_user_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User organization context missing"
        )
    return user.organization_id

# ----------------- ONBOARDING TEMPLATES (Admin/HR Only) -----------------

@router.post("/onboarding/templates", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("onboarding:template_write")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def create_template(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_onboarding_template_service.create(org_id, data, current_user.id)


@router.get("/onboarding/templates", dependencies=[Depends(PermissionRequired("onboarding:template_read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def list_templates(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_onboarding_template_service.list(org_id, query)


@router.get("/onboarding/templates/{template_id}", dependencies=[Depends(PermissionRequired("onboarding:template_read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def get_template(template_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_onboarding_template_service.get_by_id(template_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return res


@router.put("/onboarding/templates/{template_id}", dependencies=[Depends(PermissionRequired("onboarding:template_write")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def update_template(template_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_onboarding_template_service.update(template_id, org_id, data, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return res


@router.delete("/onboarding/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(PermissionRequired("onboarding:template_write")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def delete_template(template_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    hr_onboarding_template_service.delete(template_id, org_id, current_user.id)


# ----------------- ONBOARDING INSTANCES (HR/New Hire/Buddy) -----------------

@router.post("/onboarding/instances", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("onboarding:create")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def create_onboarding_instance(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_onboarding_instance_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/onboarding/instances", dependencies=[Depends(PermissionRequired("onboarding:read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def list_onboarding_instances(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_onboarding_instance_service.list(org_id, query)


@router.get("/onboarding/instances/{instance_id}", dependencies=[Depends(PermissionRequired("onboarding:read")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def get_onboarding_instance(instance_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_onboarding_instance_service.get_by_id(instance_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Onboarding instance not found")
    return res


@router.post("/onboarding/instances/{instance_id}/assign-buddy", dependencies=[Depends(PermissionRequired("onboarding:update")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def assign_buddy(instance_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    buddy_id_str = data.get("buddy_employee_id")
    if not buddy_id_str:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="buddy_employee_id is required")
    buddy_id = UUID(buddy_id_str)
    try:
        return hr_onboarding_instance_service.assign_buddy(instance_id, org_id, buddy_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.patch("/onboarding/instances/{instance_id}/tasks/{task_id}", dependencies=[Depends(PermissionRequired("onboarding:update")), Depends(EntitlementRequired("onboarding_offboarding"))])
async def update_onboarding_task(instance_id: UUID, task_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    
    # Security: Buddy/Mentor has read-only access to the onboarding instance they are assigned to,
    # but cannot modify tasks that aren't theirs. Wait! How do we check if they can modify a task?
    # HR/Admin can modify all. The new hire can modify their own tasks.
    # A buddy can only modify tasks if they are HR/Admin/Owner, but buddy is read-only.
    # Let's enforce that if user is not Admin/HR, and is the buddy, they are rejected with 403.
    # If the user is the employee, they can update tasks.
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
    
    # Retrieve instance to check buddy and employee context
    instance = hr_onboarding_instance_service.get_by_id(instance_id, org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Onboarding instance not found")
        
    if not is_admin and not is_recruiter:
        # Check if the user is the buddy/mentor (buddy has read-only access)
        if instance["buddy_employee_id"] == str(current_user.id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Buddies have read-only access to onboarding tasks")
        
        # Check if the user is the onboarding employee
        if instance["employee_id"] != str(current_user.id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Cannot modify another employee's onboarding tasks")

    try:
        return hr_onboarding_instance_service.update_task(instance_id, task_id, org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
