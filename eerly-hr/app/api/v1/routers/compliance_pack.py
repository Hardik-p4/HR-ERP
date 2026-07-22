from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List, Optional
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_legal_entity_service,
    hr_employee_statutory_id_service,
    hr_compliance_pack_service,
    hr_pack_statutory_rule_service,
    hr_pack_leave_type_service,
    hr_pack_filing_template_service
)

router = APIRouter(tags=["Compliance Pack & Statutory Management"])

def get_user_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User organization context missing"
        )
    return user.organization_id


# ----------------- LEGAL ENTITIES -----------------

@router.post("/compliance/legal-entities", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("compliance_pack"))])
async def create_legal_entity(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")
    org_id = get_user_org_id(current_user)
    return hr_legal_entity_service.create(org_id, data, current_user.id)


@router.get("/compliance/legal-entities", dependencies=[Depends(PermissionRequired("compliance:list")), Depends(EntitlementRequired("compliance_pack"))])
async def list_legal_entities(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_legal_entity_service.list(org_id, query)


# ----------------- STATUTORY REGISTERS -----------------

@router.get("/compliance/registers/wage", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance_pack"))])
async def get_wage_register(pay_period: str, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    # Accessible to Admins/Compliance Officers
    is_authorized = any(role.name in ["Administrator", "Ethics/Compliance Officer"] for role in current_user.roles)
    if not is_authorized:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Administrative privileges required")
    return hr_compliance_pack_service.generate_wage_register(org_id, pay_period)


@router.get("/compliance/registers/attendance", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance_pack"))])
async def get_attendance_register(pay_period: str, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    is_authorized = any(role.name in ["Administrator", "Ethics/Compliance Officer"] for role in current_user.roles)
    if not is_authorized:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Administrative privileges required")
    return hr_compliance_pack_service.generate_attendance_register(org_id, pay_period)


@router.get("/compliance/registers/epf", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance_pack"))])
async def get_epf_register(pay_period: str, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    is_authorized = any(role.name in ["Administrator", "Ethics/Compliance Officer"] for role in current_user.roles)
    if not is_authorized:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Administrative privileges required")
    return hr_compliance_pack_service.generate_epf_register(org_id, pay_period)


# ----------------- STATUTORY FILINGS GENERATOR -----------------

@router.post("/compliance/filings/generate", dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("compliance_pack"))])
async def generate_statutory_filing(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    is_authorized = any(role.name in ["Administrator", "Ethics/Compliance Officer"] for role in current_user.roles)
    if not is_authorized:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Administrative privileges required")
    
    pack_id = UUID(data["pack_id"]) if isinstance(data.get("pack_id"), str) else data.get("pack_id")
    period = data.get("period")
    legal_entity_id = UUID(data["legal_entity_id"]) if isinstance(data.get("legal_entity_id"), str) else data.get("legal_entity_id")
    
    if not pack_id or not period or not legal_entity_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing pack_id, period, or legal_entity_id")
        
    return hr_compliance_pack_service.generate_filing_document(org_id, pack_id, period, legal_entity_id, current_user.id)
