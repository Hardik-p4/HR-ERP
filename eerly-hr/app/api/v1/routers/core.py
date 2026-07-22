from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    organization_service,
    location_service,
    department_service,
    designation_service,
    shift_service,
    holiday_service
)

router = APIRouter(tags=["Core ERP Modules"])

# ----------------- ORGANIZATIONS -----------------
@router.post("/organizations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("org:create"))])
async def create_organization(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return organization_service.create(current_user.organization_id, data, current_user.id)

@router.get("/organizations/{org_id}", dependencies=[Depends(PermissionRequired("org:read"))])
async def get_organization(org_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = organization_service.get_by_id(org_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return res

@router.get("/organizations", dependencies=[Depends(PermissionRequired("org:list"))])
async def list_organizations(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return organization_service.list(current_user.organization_id, query)


# ----------------- LOCATIONS -----------------
@router.post("/locations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("location:create")), Depends(EntitlementRequired("basic_hr"))])
async def create_location(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return location_service.create(current_user.organization_id, data, current_user.id)

@router.get("/locations/{loc_id}", dependencies=[Depends(PermissionRequired("location:read")), Depends(EntitlementRequired("basic_hr"))])
async def get_location(loc_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = location_service.get_by_id(loc_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found")
    return res

@router.get("/locations", dependencies=[Depends(PermissionRequired("location:list")), Depends(EntitlementRequired("basic_hr"))])
async def list_locations(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return location_service.list(current_user.organization_id, query)


# ----------------- DEPARTMENTS -----------------
@router.post("/departments", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("department:create")), Depends(EntitlementRequired("basic_hr"))])
async def create_department(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return department_service.create(current_user.organization_id, data, current_user.id)

@router.get("/departments/{dept_id}", dependencies=[Depends(PermissionRequired("department:read")), Depends(EntitlementRequired("basic_hr"))])
async def get_department(dept_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = department_service.get_by_id(dept_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    return res

@router.get("/departments", dependencies=[Depends(PermissionRequired("department:list")), Depends(EntitlementRequired("basic_hr"))])
async def list_departments(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return department_service.list(current_user.organization_id, query)


# ----------------- DESIGNATIONS -----------------
@router.post("/designations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("designation:create")), Depends(EntitlementRequired("basic_hr"))])
async def create_designation(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return designation_service.create(current_user.organization_id, data, current_user.id)

@router.get("/designations/{desig_id}", dependencies=[Depends(PermissionRequired("designation:read")), Depends(EntitlementRequired("basic_hr"))])
async def get_designation(desig_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = designation_service.get_by_id(desig_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Designation not found")
    return res

@router.get("/designations", dependencies=[Depends(PermissionRequired("designation:list")), Depends(EntitlementRequired("basic_hr"))])
async def list_designations(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return designation_service.list(current_user.organization_id, query)


# ----------------- SHIFTS -----------------
@router.post("/shifts", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("shift:create")), Depends(EntitlementRequired("basic_hr"))])
async def create_shift(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return shift_service.create(current_user.organization_id, data, current_user.id)

@router.get("/shifts/{shift_id}", dependencies=[Depends(PermissionRequired("shift:read")), Depends(EntitlementRequired("basic_hr"))])
async def get_shift(shift_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = shift_service.get_by_id(shift_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shift not found")
    return res

@router.get("/shifts", dependencies=[Depends(PermissionRequired("shift:list")), Depends(EntitlementRequired("basic_hr"))])
async def list_shifts(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return shift_service.list(current_user.organization_id, query)


# ----------------- HOLIDAYS -----------------
@router.post("/holidays", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("holiday:create")), Depends(EntitlementRequired("basic_hr"))])
async def create_holiday(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return holiday_service.create(current_user.organization_id, data, current_user.id)

@router.get("/holidays/{holiday_id}", dependencies=[Depends(PermissionRequired("holiday:read")), Depends(EntitlementRequired("basic_hr"))])
async def get_holiday(holiday_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = holiday_service.get_by_id(holiday_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holiday not found")
    return res

@router.get("/holidays", dependencies=[Depends(PermissionRequired("holiday:list")), Depends(EntitlementRequired("basic_hr"))])
async def list_holidays(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return holiday_service.list(current_user.organization_id, query)
