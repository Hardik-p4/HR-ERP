from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    training_service,
    training_enrollment_service,
    performance_service
)

router = APIRouter(tags=["Talent & Performance Management"])

# ----------------- TRAINING (Gated to Enterprise via 'training') -----------------
@router.post("/trainings", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("training:create")), Depends(EntitlementRequired("training"))])
async def create_training(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return training_service.create(current_user.organization_id, data, current_user.id)

@router.get("/trainings/{training_id}", dependencies=[Depends(PermissionRequired("training:read")), Depends(EntitlementRequired("training"))])
async def get_training(training_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = training_service.get_by_id(training_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training not found")
    return res

@router.get("/trainings", dependencies=[Depends(PermissionRequired("training:list")), Depends(EntitlementRequired("training"))])
async def list_trainings(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return training_service.list(current_user.organization_id, query)


# ----------------- ENROLLMENTS (Gated to Enterprise via 'training') -----------------
@router.post("/enrollments", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("training:enroll")), Depends(EntitlementRequired("training"))])
async def create_enrollment(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return training_enrollment_service.create(current_user.organization_id, data, current_user.id)

@router.get("/enrollments/{enrollment_id}", dependencies=[Depends(PermissionRequired("training:read_enrollment")), Depends(EntitlementRequired("training"))])
async def get_enrollment(enrollment_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = training_enrollment_service.get_by_id(enrollment_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training enrollment not found")
    return res

@router.get("/enrollments", dependencies=[Depends(PermissionRequired("training:list_enrollments")), Depends(EntitlementRequired("training"))])
async def list_enrollments(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return training_enrollment_service.list(current_user.organization_id, query)


# ----------------- PERFORMANCE REVIEWS (Gated to Enterprise via 'performance') -----------------
@router.post("/performances", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:create")), Depends(EntitlementRequired("performance"))])
async def create_performance(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return performance_service.create(current_user.organization_id, data, current_user.id)

@router.get("/performances/{perf_id}", dependencies=[Depends(PermissionRequired("performance:read")), Depends(EntitlementRequired("performance"))])
async def get_performance(perf_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = performance_service.get_by_id(perf_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Performance review not found")
    return res

@router.get("/performances", dependencies=[Depends(PermissionRequired("performance:list")), Depends(EntitlementRequired("performance"))])
async def list_performances(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return performance_service.list(current_user.organization_id, query)
