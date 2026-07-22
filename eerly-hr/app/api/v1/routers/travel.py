from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import hr_travel_request_service, hr_per_diem_policy_service

router = APIRouter(tags=["Travel Management"])

def get_user_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User organization context missing"
        )
    return user.organization_id

# ----------------- PER-DIEM POLICIES (Admin Only) -----------------

@router.post("/travel/per-diems", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("travel:create")), Depends(EntitlementRequired("travel_expenses"))])
async def create_per_diem(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")
    org_id = get_user_org_id(current_user)
    return hr_per_diem_policy_service.create(org_id, data, current_user.id)


@router.get("/travel/per-diems/{policy_id}", dependencies=[Depends(PermissionRequired("travel:read")), Depends(EntitlementRequired("travel_expenses"))])
async def get_per_diem(policy_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_per_diem_policy_service.get_by_id(policy_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Per-diem policy not found")
    return res


@router.get("/travel/per-diems", dependencies=[Depends(PermissionRequired("travel:list")), Depends(EntitlementRequired("travel_expenses"))])
async def list_per_diems(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_per_diem_policy_service.list(org_id, query)


@router.delete("/travel/per-diems/{policy_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(PermissionRequired("travel:approve")), Depends(EntitlementRequired("travel_expenses"))])
async def delete_per_diem(policy_id: UUID, current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")
    org_id = get_user_org_id(current_user)
    res = hr_per_diem_policy_service.delete(policy_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Per-diem policy not found")


# ----------------- TRAVEL REQUESTS -----------------

@router.post("/travel/requests", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("travel:create")), Depends(EntitlementRequired("travel_expenses"))])
async def create_travel_request(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    destination = data.get("destination")
    destination_tier = data.get("destination_tier", "Domestic")
    start_date_str = data.get("start_date")
    end_date_str = data.get("end_date")
    purpose = data.get("purpose")
    estimated_cost_str = data.get("estimated_cost", "0.00")

    if not destination or not start_date_str or not end_date_str or not purpose:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required travel fields")

    from datetime import date
    from decimal import Decimal
    try:
        start_date = date.fromisoformat(start_date_str)
        end_date = date.fromisoformat(end_date_str)
        estimated_cost = Decimal(str(estimated_cost_str))
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid date or cost formats")

    req_employee_id = current_user.id
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_manager = any(role.name == "Manager" for role in current_user.roles)
    
    if (is_admin or is_manager) and data.get("employee_id"):
        req_employee_id = UUID(data["employee_id"])

    org_id = get_user_org_id(current_user)
    return hr_travel_request_service.create_request(
        organization_id=org_id,
        employee_id=req_employee_id,
        destination=destination,
        destination_tier=destination_tier,
        start_date=start_date,
        end_date=end_date,
        purpose=purpose,
        estimated_cost=estimated_cost,
        created_by=current_user.id
    )


@router.get("/travel/requests/{request_id}", dependencies=[Depends(PermissionRequired("travel:read")), Depends(EntitlementRequired("travel_expenses"))])
async def get_travel_request(request_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_travel_request_service.get_by_id(request_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Travel request not found")
    return res


@router.get("/travel/requests", dependencies=[Depends(PermissionRequired("travel:list")), Depends(EntitlementRequired("travel_expenses"))])
async def list_travel_requests(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_travel_request_service.list(org_id, query)


@router.post("/travel/requests/{request_id}/approve", dependencies=[Depends(PermissionRequired("travel:approve")), Depends(EntitlementRequired("travel_expenses"))])
async def approve_travel_request(request_id: UUID, current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_manager = any(role.name == "Manager" for role in current_user.roles)
    if not is_admin and not is_manager:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Managers/Admins only")

    org_id = get_user_org_id(current_user)
    try:
        res = hr_travel_request_service.approve_request(request_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Travel request not found")
    return res


@router.post("/travel/requests/{request_id}/reject", dependencies=[Depends(PermissionRequired("travel:approve")), Depends(EntitlementRequired("travel_expenses"))])
async def reject_travel_request(request_id: UUID, current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_manager = any(role.name == "Manager" for role in current_user.roles)
    if not is_admin and not is_manager:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Managers/Admins only")

    org_id = get_user_org_id(current_user)
    try:
        res = hr_travel_request_service.reject_request(request_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Travel request not found")
    return res
