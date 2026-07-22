from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List, Optional
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_salary_structure_service,
    hr_statutory_rule_service,
    hr_tax_slab_service,
    hr_payroll_run_service,
    hr_payslip_service,
    hr_compensation_revision_service,
    hr_garnishment_service
)

router = APIRouter(tags=["Payroll Management"])

def get_user_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User organization context missing"
        )
    return user.organization_id

# ----------------- SALARY STRUCTURES (Restricted) -----------------

@router.post("/payroll/salary-structures", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("payroll"))])
async def create_salary_structure(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")
    
    org_id = get_user_org_id(current_user)
    return hr_salary_structure_service.create(org_id, data, current_user.id)


@router.get("/payroll/salary-structures/{employee_id}", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("payroll"))])
async def get_salary_structure(employee_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    
    # Non-admin can only fetch their own structure
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin and current_user.id != employee_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Can only view own salary structure")

    res = hr_salary_structure_service.get_by_employee_id(employee_id, org_id, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salary structure not found")
    return res


# ----------------- STATUTORY RULES (Admin Only) -----------------

@router.post("/payroll/statutory-rules", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("payroll"))])
async def create_statutory_rule(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    org_id = get_user_org_id(current_user)
    return hr_statutory_rule_service.create(org_id, data, current_user.id)


@router.get("/payroll/statutory-rules", dependencies=[Depends(PermissionRequired("payroll:list")), Depends(EntitlementRequired("payroll"))])
async def list_statutory_rules(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    org_id = get_user_org_id(current_user)
    return hr_statutory_rule_service.list(org_id, query)


# ----------------- TAX SLABS (Admin Only) -----------------

@router.post("/payroll/tax-slabs", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("payroll"))])
async def create_tax_slab(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    org_id = get_user_org_id(current_user)
    return hr_tax_slab_service.create(org_id, data, current_user.id)


@router.get("/payroll/tax-slabs", dependencies=[Depends(PermissionRequired("payroll:list")), Depends(EntitlementRequired("payroll"))])
async def list_tax_slabs(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    org_id = get_user_org_id(current_user)
    return hr_tax_slab_service.list(org_id, query)


# ----------------- PAYROLL RUNS (Admin Only) -----------------

@router.post("/payroll/runs", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("payroll"))])
async def trigger_payroll_run(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    pay_period = data.get("pay_period")
    reprocess = data.get("reprocess", False)
    if not pay_period:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="pay_period is required")

    org_id = get_user_org_id(current_user)
    try:
        return hr_payroll_run_service.create_run(org_id, pay_period, current_user.id, reprocess)
    except ValueError as e:
        msg = str(e)
        if "already exists" in msg:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)


@router.get("/payroll/runs", dependencies=[Depends(PermissionRequired("payroll:list")), Depends(EntitlementRequired("payroll"))])
async def list_payroll_runs(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    org_id = get_user_org_id(current_user)
    return hr_payroll_run_service.list(org_id, query)


@router.get("/payroll/runs/{run_id}", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("payroll"))])
async def get_payroll_run(run_id: UUID, current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    org_id = get_user_org_id(current_user)
    res = hr_payroll_run_service.get_by_id(run_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payroll run not found")
    return res


# ----------------- PAYSLIPS -----------------

@router.get("/payroll/payslips", dependencies=[Depends(PermissionRequired("payroll:list")), Depends(EntitlementRequired("payroll"))])
async def list_payslips(
    payroll_run_id: Optional[UUID] = None,
    employee_id: Optional[UUID] = None,
    query: QueryParams = Depends(),
    current_user: Employee = Depends(get_current_user)
):
    org_id = get_user_org_id(current_user)
    return hr_payslip_service.list_payslips(
        organization_id=org_id,
        payroll_run_id=payroll_run_id,
        employee_id=employee_id,
        query=query
    )


@router.get("/payroll/payslips/{payslip_id}", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("payroll"))])
async def get_payslip(payslip_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_payslip_service.get_by_id_with_audit(payslip_id, org_id, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payslip not found")
    return res


# ----------------- COMPENSATION REVISIONS -----------------

@router.post("/payroll/compensation-revisions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("payroll"))])
async def create_compensation_revision(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    employee_id_str = data.get("employee_id")
    old_structure_id_str = data.get("old_structure_id")
    new_structure_id_str = data.get("new_structure_id")
    effective_date_str = data.get("effective_date")

    if not employee_id_str or not new_structure_id_str or not effective_date_str:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required revision fields")

    from datetime import date
    try:
        employee_id = UUID(employee_id_str)
        old_structure_id = UUID(old_structure_id_str) if old_structure_id_str else None
        new_structure_id = UUID(new_structure_id_str)
        effective_date = date.fromisoformat(effective_date_str)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid UUID or date formats")

    org_id = get_user_org_id(current_user)
    return hr_compensation_revision_service.create_revision(
        organization_id=org_id,
        employee_id=employee_id,
        old_structure_id=old_structure_id,
        new_structure_id=new_structure_id,
        effective_date=effective_date,
        created_by=current_user.id
    )


@router.post("/payroll/compensation-revisions/{revision_id}/approve", dependencies=[Depends(PermissionRequired("payroll:approve")), Depends(EntitlementRequired("payroll"))])
async def approve_compensation_revision(revision_id: UUID, current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    org_id = get_user_org_id(current_user)
    try:
        res = hr_compensation_revision_service.approve_revision(revision_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compensation revision not found")
    return res


# ----------------- GARNISHMENTS (Admin Only) -----------------

@router.post("/payroll/garnishments", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("payroll:create")), Depends(EntitlementRequired("payroll"))])
async def create_garnishment(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    employee_id_str = data.get("employee_id")
    garn_type = data.get("type")
    amount_or_percentage_val = data.get("amount_or_percentage")
    is_percentage = data.get("is_percentage", False)
    effective_from_str = data.get("effective_from")
    effective_to_str = data.get("effective_to")

    if not employee_id_str or not garn_type or amount_or_percentage_val is None or not effective_from_str:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required garnishment fields")

    from datetime import date
    from decimal import Decimal
    try:
        employee_id = UUID(employee_id_str)
        amount_or_percentage = Decimal(str(amount_or_percentage_val))
        effective_from = date.fromisoformat(effective_from_str)
        effective_to = date.fromisoformat(effective_to_str) if effective_to_str else None
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid numeric or date formats")

    org_id = get_user_org_id(current_user)
    return hr_garnishment_service.create(
        organization_id=org_id,
        data={
            "employee_id": employee_id,
            "type": garn_type,
            "amount_or_percentage": amount_or_percentage,
            "is_percentage": is_percentage,
            "effective_from": effective_from,
            "effective_to": effective_to,
            "is_active": True
        },
        created_by=current_user.id
    )


@router.get("/payroll/garnishments/{employee_id}", dependencies=[Depends(PermissionRequired("payroll:read")), Depends(EntitlementRequired("payroll"))])
async def list_employee_garnishments(employee_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin and current_user.id != employee_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Can only view own garnishments")

    from app.services.stubs import employee_service
    emp = employee_service.get_by_id(employee_id, org_id)
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

    return hr_garnishment_service.list_by_employee(employee_id, org_id)
