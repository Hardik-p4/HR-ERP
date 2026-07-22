from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import hr_expense_claim_service, hr_corporate_card_transaction_service

router = APIRouter(tags=["Expense Management"])

def get_user_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User organization context missing"
        )
    return user.organization_id

# ----------------- EXPENSE CLAIMS -----------------

@router.post("/expenses/claims", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("expense:create")), Depends(EntitlementRequired("travel_expenses"))])
async def create_expense_claim(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    employee_id_str = data.get("employee_id")
    travel_request_id_str = data.get("travel_request_id")
    currency = data.get("currency", "USD")
    line_items = data.get("line_items", [])

    if not line_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Claims must have at least one line item")

    employee_id = current_user.id
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_manager = any(role.name == "Manager" for role in current_user.roles)
    
    if (is_admin or is_manager) and employee_id_str:
        employee_id = UUID(employee_id_str)

    travel_request_id = UUID(travel_request_id_str) if travel_request_id_str else None

    # Validate each line item has category, amount, currency, expense_date
    for idx, item in enumerate(line_items):
        if not item.get("category") or not item.get("amount") or not item.get("currency") or not item.get("expense_date"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Line item at index {idx} is missing required fields")

    org_id = get_user_org_id(current_user)
    return hr_expense_claim_service.create_claim(
        organization_id=org_id,
        employee_id=employee_id,
        travel_request_id=travel_request_id,
        currency=currency,
        line_items_data=line_items,
        created_by=current_user.id
    )


@router.get("/expenses/claims/{claim_id}", dependencies=[Depends(PermissionRequired("expense:read")), Depends(EntitlementRequired("travel_expenses"))])
async def get_expense_claim(claim_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_expense_claim_service.get_by_id(claim_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense claim not found")
    return res


@router.get("/expenses/claims", dependencies=[Depends(PermissionRequired("expense:list")), Depends(EntitlementRequired("travel_expenses"))])
async def list_expense_claims(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_expense_claim_service.list(org_id, query)


@router.post("/expenses/claims/{claim_id}/approve", dependencies=[Depends(PermissionRequired("expense:approve")), Depends(EntitlementRequired("travel_expenses"))])
async def approve_expense_claim(claim_id: UUID, current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_manager = any(role.name == "Manager" for role in current_user.roles)
    if not is_admin and not is_manager:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Managers/Admins only")

    org_id = get_user_org_id(current_user)
    try:
        res = hr_expense_claim_service.approve_claim_by_manager(claim_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense claim not found")
    return res


@router.post("/expenses/claims/{claim_id}/finance-approve", dependencies=[Depends(PermissionRequired("expense:finance_approve")), Depends(EntitlementRequired("travel_expenses"))])
async def finance_approve_expense_claim(claim_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        res = hr_expense_claim_service.approve_claim_by_finance(claim_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense claim not found")
    return res


@router.post("/expenses/claims/{claim_id}/reject", dependencies=[Depends(PermissionRequired("expense:approve")), Depends(EntitlementRequired("travel_expenses"))])
async def reject_expense_claim(claim_id: UUID, current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_manager = any(role.name == "Manager" for role in current_user.roles)
    if not is_admin and not is_manager:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Managers/Admins only")

    org_id = get_user_org_id(current_user)
    try:
        res = hr_expense_claim_service.reject_claim(claim_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense claim not found")
    return res


@router.post("/expenses/claims/{claim_id}/reimburse", dependencies=[Depends(PermissionRequired("expense:finance_approve")), Depends(EntitlementRequired("travel_expenses"))])
async def reimburse_expense_claim(claim_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    reimbursement_ref = data.get("reimbursement_ref")
    if not reimbursement_ref:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="reimbursement_ref is required")

    org_id = get_user_org_id(current_user)
    try:
        res = hr_expense_claim_service.reimburse_claim(claim_id, org_id, reimbursement_ref, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense claim not found")
    return res


@router.get("/expenses/claims/{claim_id}/flags", dependencies=[Depends(PermissionRequired("expense:read")), Depends(EntitlementRequired("travel_expenses"))])
async def list_claim_policy_flags(claim_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_expense_claim_service.get_by_id(claim_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense claim not found")
    return hr_expense_claim_service.list_policy_flags(claim_id, org_id)


# ----------------- CORPORATE CARD TRANSACTIONS -----------------

@router.post("/expenses/cards/transactions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("expense:create")), Depends(EntitlementRequired("travel_expenses"))])
async def create_card_transaction(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")
    org_id = get_user_org_id(current_user)
    return hr_corporate_card_transaction_service.create(org_id, data, current_user.id)


@router.post("/expenses/cards/transactions/{transaction_id}/match", dependencies=[Depends(PermissionRequired("expense:create")), Depends(EntitlementRequired("travel_expenses"))])
async def match_card_transaction(transaction_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    claim_id_str = data.get("claim_id")
    if not claim_id_str:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="claim_id is required")
        
    org_id = get_user_org_id(current_user)
    try:
        claim_id = UUID(claim_id_str)
        res = hr_corporate_card_transaction_service.match_transaction(transaction_id, claim_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Corporate card transaction not found")
    return res


@router.get("/expenses/cards/transactions", dependencies=[Depends(PermissionRequired("expense:read")), Depends(EntitlementRequired("travel_expenses"))])
async def list_card_transactions(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_corporate_card_transaction_service.list(org_id, query)
