from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_loa_case_service,
    hr_loa_documentation_service,
    hr_loa_extension_service
)

router = APIRouter(tags=["Leave of Absence Case Management"])

def get_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Organization context required")
    return user.organization_id

# ----------------- LOA CASES -----------------

@router.post("/loa/cases", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("loa:write")), Depends(EntitlementRequired("talent_compliance"))])
async def create_loa_case(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_loa_case_service.create_loa_case(org_id, data, current_user.id)

@router.get("/loa/cases/{case_id}", dependencies=[Depends(PermissionRequired("loa:read")), Depends(EntitlementRequired("talent_compliance"))])
async def get_loa_case(case_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_loa_case_service.get_by_id(case_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave of Absence case not found")
    return res

@router.get("/loa/cases", dependencies=[Depends(PermissionRequired("loa:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_loa_cases(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_loa_case_service.list(org_id, query)

@router.put("/loa/cases/{case_id}", dependencies=[Depends(PermissionRequired("loa:write")), Depends(EntitlementRequired("talent_compliance"))])
async def update_loa_case(case_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_loa_case_service.update(case_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave of Absence case not found")
    return res

@router.delete("/loa/cases/{case_id}", dependencies=[Depends(PermissionRequired("loa:write")), Depends(EntitlementRequired("talent_compliance"))])
async def delete_loa_case(case_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_loa_case_service.delete(case_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave of Absence case not found")
    return {"success": True}

# ----------------- LOA DOCUMENTATION -----------------

@router.post("/loa/cases/{case_id}/documentations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("loa:write")), Depends(EntitlementRequired("talent_compliance"))])
async def create_loa_documentation(case_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    payload = data.copy()
    payload["loa_case_id"] = str(case_id)
    return hr_loa_documentation_service.create(org_id, payload, current_user.id)

@router.get("/loa/cases/{case_id}/documentations", dependencies=[Depends(PermissionRequired("loa:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_loa_documentations(case_id: UUID, query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res_case = hr_loa_case_service.get_by_id(case_id, org_id)
    if res_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave of Absence case not found")
    # Filter by case_id
    res = hr_loa_documentation_service.list(org_id, query)
    filtered_items = [item for item in res["items"] if item["loa_case_id"] == str(case_id)]
    return {
        "items": filtered_items,
        "total": len(filtered_items),
        "page": query.page,
        "limit": query.limit
    }

# ----------------- LOA EXTENSIONS -----------------

@router.post("/loa/cases/{case_id}/extensions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("loa:write")), Depends(EntitlementRequired("talent_compliance"))])
async def create_loa_extension(case_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    payload = data.copy()
    payload["loa_case_id"] = str(case_id)
    payload["approved"] = False
    return hr_loa_extension_service.create(org_id, payload, current_user.id)

@router.post("/loa/extensions/{extension_id}/approve", dependencies=[Depends(PermissionRequired("loa:write")), Depends(EntitlementRequired("talent_compliance"))])
async def approve_loa_extension(extension_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_loa_extension_service.approve_extension(extension_id, org_id, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave of Absence extension not found")
    return res
