from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_salary_advance_request_service,
    hr_earned_wage_access_record_service,
    hr_employee_loan_service,
    hr_workforce_transfer_service,
    hr_org_unit_change_service,
    hr_alumni_record_service,
    hr_internal_opportunity_service,
    hr_marketplace_match_service,
)

router = APIRouter(tags=["Scale Features & Restructuring"])

# ----------------- SALARY ADVANCES -----------------

@router.post("/admin/financial/salary-advances", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("scale_features"))])
async def create_salary_advance(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_salary_advance_request_service.create(current_user.organization_id, data, current_user.id)

@router.get("/admin/financial/salary-advances", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("scale_features"))])
async def list_salary_advances(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_salary_advance_request_service.list(current_user.organization_id, query)

@router.get("/admin/financial/salary-advances/{advance_id}", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("scale_features"))])
async def get_salary_advance(advance_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = hr_salary_advance_request_service.get_by_id(advance_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salary advance request not found")
    return res


# ----------------- EARNED WAGE ACCESS -----------------

@router.post("/admin/financial/ewa", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("scale_features"))])
async def create_ewa_record(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_earned_wage_access_record_service.create(current_user.organization_id, data, current_user.id)

@router.get("/admin/financial/ewa", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("scale_features"))])
async def list_ewa_records(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_earned_wage_access_record_service.list(current_user.organization_id, query)


# ----------------- EMPLOYEE LOANS -----------------

@router.post("/admin/financial/loans", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("scale_features"))])
async def create_employee_loan(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_employee_loan_service.create(current_user.organization_id, data, current_user.id)

@router.get("/admin/financial/loans", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("scale_features"))])
async def list_employee_loans(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_employee_loan_service.list(current_user.organization_id, query)

@router.get("/admin/financial/loans/{loan_id}", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("scale_features"))])
async def get_employee_loan(loan_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = hr_employee_loan_service.get_by_id(loan_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee loan not found")
    return res


# ----------------- WORKFORCE TRANSFERS -----------------

@router.post("/admin/restructuring/transfers", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("scale_features"))])
async def create_workforce_transfer(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_workforce_transfer_service.transfer_single(
        current_user.organization_id,
        UUID(data["employee_id"]),
        UUID(data["to_legal_entity_id"]),
        date.fromisoformat(data["transfer_date"]),
        data.get("transfer_type", "Individual"),
        current_user.id
    )

@router.post("/admin/restructuring/transfers/bulk", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("scale_features"))])
async def bulk_workforce_transfer(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_workforce_transfer_service.bulk_transfer(current_user.organization_id, data, current_user.id)

@router.get("/admin/restructuring/transfers", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("scale_features"))])
async def list_workforce_transfers(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_workforce_transfer_service.list(current_user.organization_id, query)


# ----------------- ORG UNIT CHANGES -----------------

@router.post("/admin/restructuring/org-unit-changes", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("scale_features"))])
async def create_org_unit_change(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_org_unit_change_service.create(current_user.organization_id, data, current_user.id)

@router.get("/admin/restructuring/org-unit-changes", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("scale_features"))])
async def list_org_unit_changes(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_org_unit_change_service.list(current_user.organization_id, query)


# ----------------- ALUMNI -----------------

@router.get("/admin/alumni/rehire-check", dependencies=[Depends(PermissionRequired("recruiting:read")), Depends(EntitlementRequired("scale_features"))])
async def check_alumni_rehire(email: str, current_user: Employee = Depends(get_current_user)):
    return hr_alumni_record_service.rehire_check(current_user.organization_id, email)

@router.post("/admin/alumni", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:create")), Depends(EntitlementRequired("scale_features"))])
async def create_alumni_record(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_alumni_record_service.create(current_user.organization_id, data, current_user.id)

@router.get("/admin/alumni", dependencies=[Depends(PermissionRequired("recruiting:read")), Depends(EntitlementRequired("scale_features"))])
async def list_alumni_records(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_alumni_record_service.list(current_user.organization_id, query)


# ----------------- INTERNAL TALENT MARKETPLACE -----------------

@router.post("/admin/marketplace/opportunities", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:create")), Depends(EntitlementRequired("scale_features"))])
async def create_internal_opportunity(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_internal_opportunity_service.create(current_user.organization_id, data, current_user.id)

@router.get("/admin/marketplace/opportunities", dependencies=[Depends(PermissionRequired("recruiting:read")), Depends(EntitlementRequired("scale_features"))])
async def list_internal_opportunities(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_internal_opportunity_service.list(current_user.organization_id, query)

@router.get("/admin/marketplace/matches/matches-for-employee/{employee_id}", dependencies=[Depends(PermissionRequired("recruiting:read")), Depends(EntitlementRequired("scale_features"))])
async def get_matches_for_employee(employee_id: UUID, current_user: Employee = Depends(get_current_user)):
    from app.services.stubs import employee_service
    emp = employee_service.get_by_id(employee_id, current_user.organization_id)
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    return hr_marketplace_match_service.get_matches_for_employee(current_user.organization_id, employee_id)
