from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    attendance_service,
    leave_service
)

router = APIRouter(tags=["HR Operations & Payroll"])

# ----------------- ATTENDANCE -----------------
@router.post("/attendances", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("attendance:create")), Depends(EntitlementRequired("attendance"))])
async def create_attendance(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return attendance_service.create(current_user.organization_id, data, current_user.id)

@router.get("/attendances/{attendance_id}", dependencies=[Depends(PermissionRequired("attendance:read")), Depends(EntitlementRequired("attendance"))])
async def get_attendance(attendance_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = attendance_service.get_by_id(attendance_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance not found")
    return res

@router.get("/attendances", dependencies=[Depends(PermissionRequired("attendance:list")), Depends(EntitlementRequired("attendance"))])
async def list_attendances(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return attendance_service.list(current_user.organization_id, query)


# ----------------- LEAVES -----------------
@router.post("/leaves", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("leave:create")), Depends(EntitlementRequired("leaves"))])
async def create_leave(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return leave_service.create(current_user.organization_id, data, current_user.id)

@router.get("/leaves/{leave_id}", dependencies=[Depends(PermissionRequired("leave:read")), Depends(EntitlementRequired("leaves"))])
async def get_leave(leave_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = leave_service.get_by_id(leave_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave not found")
    return res

@router.get("/leaves", dependencies=[Depends(PermissionRequired("leave:list")), Depends(EntitlementRequired("leaves"))])
async def list_leaves(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return leave_service.list(current_user.organization_id, query)

