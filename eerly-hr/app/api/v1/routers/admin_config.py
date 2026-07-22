from typing import Dict, Any, List
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from app.database.models.auth import Employee
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.utils.query import QueryParams
from app.services.stubs import (
    hr_custom_field_definition_service,
    hr_custom_field_value_service,
    hr_approval_chain_definition_service,
    hr_integration_config_service,
    hr_role_service,
    hr_permission_service
)

router = APIRouter(tags=["HRIS Self-Service Administration"])

# ================= CUSTOM FIELD DEFINITIONS =================

@router.post("/admin/custom-fields/definitions", status_code=201, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def create_custom_field_definition(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_custom_field_definition_service.create(org_id, payload, current_user.id)


@router.get("/admin/custom-fields/definitions", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("self_service_admin"))])
async def list_custom_field_definitions(
    limit: int = 100,
    offset: int = 0,
    search: str = None,
    current_user: Employee = Depends(get_current_user)
):
    org_id = current_user.organization_id
    return hr_custom_field_definition_service.list(org_id, QueryParams(limit=limit, offset=offset, search=search))


@router.patch("/admin/custom-fields/definitions/{definition_id}", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def update_custom_field_definition(definition_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_custom_field_definition_service.update(org_id, definition_id, payload, current_user.id)


@router.delete("/admin/custom-fields/definitions/{definition_id}", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def delete_custom_field_definition(definition_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_custom_field_definition_service.delete(org_id, definition_id, current_user.id)


# ================= CUSTOM FIELD VALUES =================

@router.post("/admin/custom-fields/values", status_code=201, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def set_custom_field_value(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_custom_field_value_service.set_value(org_id, payload, current_user.id)


@router.get("/admin/custom-fields/values", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("self_service_admin"))])
async def list_custom_field_values(
    limit: int = 100,
    offset: int = 0,
    current_user: Employee = Depends(get_current_user)
):
    org_id = current_user.organization_id
    return hr_custom_field_value_service.list(org_id, QueryParams(limit=limit, offset=offset))


# ================= APPROVAL CHAIN DESIGNER =================

@router.post("/admin/approval-chains", status_code=201, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def create_approval_chain(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_approval_chain_definition_service.create(org_id, payload, current_user.id)


@router.get("/admin/approval-chains", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("self_service_admin"))])
async def list_approval_chains(
    limit: int = 100,
    offset: int = 0,
    current_user: Employee = Depends(get_current_user)
):
    org_id = current_user.organization_id
    return hr_approval_chain_definition_service.list(org_id, QueryParams(limit=limit, offset=offset))


@router.patch("/admin/approval-chains/{chain_id}", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def update_approval_chain(chain_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_approval_chain_definition_service.update(org_id, chain_id, payload, current_user.id)


@router.delete("/admin/approval-chains/{chain_id}", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def delete_approval_chain(chain_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_approval_chain_definition_service.delete(org_id, chain_id, current_user.id)


# ================= ROLE & PERMISSION CONFIGURATION =================

@router.post("/admin/roles", status_code=201, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def create_role(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_role_service.create(org_id, payload, current_user.id)


@router.get("/admin/roles", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("self_service_admin"))])
async def list_roles(
    limit: int = 100,
    offset: int = 0,
    current_user: Employee = Depends(get_current_user)
):
    org_id = current_user.organization_id
    return hr_role_service.list(org_id, QueryParams(limit=limit, offset=offset))


@router.patch("/admin/roles/{role_id}", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def update_role(role_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_role_service.update(org_id, role_id, payload, current_user.id)


@router.delete("/admin/roles/{role_id}", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def delete_role(role_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_role_service.delete(org_id, role_id, current_user.id)


@router.post("/admin/roles/{role_id}/permissions", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def assign_role_permissions(role_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    permission_ids = [UUID(pid) for pid in payload.get("permission_ids", [])]
    return hr_role_service.assign_permissions_to_role(org_id, role_id, permission_ids, current_user.id)


@router.get("/admin/permissions", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("self_service_admin"))])
async def list_permissions(
    limit: int = 100,
    offset: int = 0,
    current_user: Employee = Depends(get_current_user)
):
    org_id = current_user.organization_id
    return hr_permission_service.list(org_id, QueryParams(limit=limit, offset=offset))


# ================= THIRD-PARTY INTEGRATIONS =================

@router.post("/admin/integrations", status_code=201, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def create_integration_config(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_integration_config_service.create(org_id, payload, current_user.id)


@router.get("/admin/integrations", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("self_service_admin"))])
async def list_integration_configs(
    limit: int = 100,
    offset: int = 0,
    current_user: Employee = Depends(get_current_user)
):
    org_id = current_user.organization_id
    return hr_integration_config_service.list(org_id, QueryParams(limit=limit, offset=offset))


@router.patch("/admin/integrations/{integration_id}", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def update_integration_config(integration_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_integration_config_service.update(org_id, integration_id, payload, current_user.id)


@router.delete("/admin/integrations/{integration_id}", dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("self_service_admin"))])
async def delete_integration_config(integration_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_integration_config_service.delete(org_id, integration_id, current_user.id)
