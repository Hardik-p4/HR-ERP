from datetime import date, datetime
from uuid import UUID
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session.session import get_db
from app.database.models import Employee
from app.database.models.analytics_engagement_extensions import HRContingentWorker
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.utils.query import QueryParams
from app.services.stubs import (
    hr_helpdesk_ticket_service,
    hr_visa_record_service,
    hr_relocation_request_service,
    hr_benefit_plan_service,
    hr_benefit_enrollment_service,
    hr_contingent_worker_service,
    hr_statement_of_work_service,
    hr_fleet_vehicle_service,
    hr_fleet_maintenance_record_service
)

router = APIRouter(tags=["Extensions (Mobility, Benefits, Contractors, Fleet, Helpdesk)"])


# =========================================================================
# PART C: AI-ASSISTED HR HELPDESK TICKETS
# =========================================================================

@router.post("/helpdesk/tickets", status_code=201, dependencies=[Depends(PermissionRequired("helpdesk:read")), Depends(EntitlementRequired("helpdesk"))])
async def create_helpdesk_ticket(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    payload["employee_id"] = str(current_user.id)
    return hr_helpdesk_ticket_service.create(org_id, payload, current_user.id)


@router.get("/helpdesk/tickets", dependencies=[Depends(PermissionRequired("helpdesk:read")), Depends(EntitlementRequired("helpdesk"))])
async def list_helpdesk_tickets(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_helpdesk_ticket_service.list(org_id, QueryParams(limit=100))


@router.patch("/helpdesk/tickets/{ticket_id}", dependencies=[Depends(PermissionRequired("helpdesk:write")), Depends(EntitlementRequired("helpdesk"))])
async def update_helpdesk_ticket(ticket_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_helpdesk_ticket_service.update(org_id, ticket_id, payload, current_user.id)


# =========================================================================
# PART D: GLOBAL MOBILITY & IMMIGRATION
# =========================================================================

@router.post("/mobility/visas", status_code=201, dependencies=[Depends(PermissionRequired("mobility:write")), Depends(EntitlementRequired("mobility"))])
async def create_visa_record(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_visa_record_service.create(org_id, payload, current_user.id)


@router.get("/mobility/visas", dependencies=[Depends(PermissionRequired("mobility:read")), Depends(EntitlementRequired("mobility"))])
async def list_visa_records(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_visa_record_service.list(org_id, QueryParams(limit=100))


@router.post("/mobility/relocations", status_code=201, dependencies=[Depends(PermissionRequired("mobility:write")), Depends(EntitlementRequired("mobility"))])
async def create_relocation_request(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_relocation_request_service.create(org_id, payload, current_user.id)


@router.get("/mobility/relocations", dependencies=[Depends(PermissionRequired("mobility:read")), Depends(EntitlementRequired("mobility"))])
async def list_relocation_requests(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_relocation_request_service.list(org_id, QueryParams(limit=100))


# =========================================================================
# BENEFITS ADMINISTRATION
# =========================================================================

@router.post("/benefits/plans", status_code=201, dependencies=[Depends(PermissionRequired("benefits:write")), Depends(EntitlementRequired("benefits"))])
async def create_benefit_plan(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_benefit_plan_service.create(org_id, payload, current_user.id)


@router.get("/benefits/plans", dependencies=[Depends(PermissionRequired("benefits:read")), Depends(EntitlementRequired("benefits"))])
async def list_benefit_plans(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_benefit_plan_service.list(org_id, QueryParams(limit=100))


@router.post("/benefits/enrollments", status_code=201, dependencies=[Depends(PermissionRequired("benefits:read")), Depends(EntitlementRequired("benefits"))])
async def enroll_in_benefit_plan(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    payload["employee_id"] = str(current_user.id)
    return hr_benefit_enrollment_service.create(org_id, payload, current_user.id)


@router.get("/benefits/enrollments", dependencies=[Depends(PermissionRequired("benefits:read")), Depends(EntitlementRequired("benefits"))])
async def list_benefit_enrollments(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_benefit_enrollment_service.list(org_id, QueryParams(limit=100))


# =========================================================================
# CONTINGENT WORKFORCE MANAGEMENT
# =========================================================================

@router.post("/contractors/workers", status_code=201, dependencies=[Depends(PermissionRequired("contractors:write")), Depends(EntitlementRequired("contractors"))])
async def create_contingent_worker(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_contingent_worker_service.create(org_id, payload, current_user.id)


@router.get("/contractors/workers", dependencies=[Depends(PermissionRequired("contractors:read")), Depends(EntitlementRequired("contractors"))])
async def list_contingent_workers(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_contingent_worker_service.list(org_id, QueryParams(limit=100))


@router.post("/contractors/workers/{worker_id}/convert", dependencies=[Depends(PermissionRequired("contractors:write")), Depends(EntitlementRequired("contractors"))])
async def convert_contractor(worker_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_contingent_worker_service.convert_to_employee(worker_id, org_id, current_user.id)


@router.post("/contractors/sow", status_code=201, dependencies=[Depends(PermissionRequired("contractors:write")), Depends(EntitlementRequired("contractors"))])
async def create_statement_of_work(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_statement_of_work_service.create(org_id, payload, current_user.id)


@router.get("/contractors/sow", dependencies=[Depends(PermissionRequired("contractors:read")), Depends(EntitlementRequired("contractors"))])
async def list_statements_of_work(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_statement_of_work_service.list(org_id, QueryParams(limit=100))


# =========================================================================
# FLEET MANAGEMENT
# =========================================================================

@router.post("/fleet/vehicles", status_code=201, dependencies=[Depends(PermissionRequired("fleet:write")), Depends(EntitlementRequired("fleet"))])
async def create_fleet_vehicle(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_fleet_vehicle_service.create(org_id, payload, current_user.id)


@router.get("/fleet/vehicles", dependencies=[Depends(PermissionRequired("fleet:read")), Depends(EntitlementRequired("fleet"))])
async def list_fleet_vehicles(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_fleet_vehicle_service.list(org_id, QueryParams(limit=100))


@router.post("/fleet/maintenance", status_code=201, dependencies=[Depends(PermissionRequired("fleet:write")), Depends(EntitlementRequired("fleet"))])
async def create_maintenance_record(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_fleet_maintenance_record_service.create(org_id, payload, current_user.id)


@router.get("/fleet/maintenance", dependencies=[Depends(PermissionRequired("fleet:read")), Depends(EntitlementRequired("fleet"))])
async def list_maintenance_records(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_fleet_maintenance_record_service.list(org_id, QueryParams(limit=100))
