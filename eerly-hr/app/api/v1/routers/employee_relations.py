from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_grievance_service,
    hr_er_case_service,
    hr_disciplinary_action_service,
    hr_investigation_record_service,
    hr_union_relations_record_service,
    hr_whistleblower_report_service,
    hr_compliance_obligation_service,
    hr_compliance_completion_service,
    hr_eeo_privacy_request_service,
    hr_work_authorization_record_service
)

er_router = APIRouter(prefix="/employee-relations", tags=["Employee Relations & Case Management"])
compliance_router = APIRouter(prefix="/compliance", tags=["Compliance Calendar & Statutory Audit"])

def get_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Organization context required")
    return user.organization_id

# ----------------- GRIEVANCES -----------------

@er_router.post("/grievances", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee_relations:write")), Depends(EntitlementRequired("employee_relations"))])
async def create_grievance(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    # Grievance filing - supports filer anonymity request preference
    if data.get("anonymity_requested"):
        # Filer requested anonymity preference, but we still track filed_by in DB under security context,
        # but the API can hide it or RLS can handle it.
        pass
    # Force set filed_by if not anonymous preference, or always track but handle display
    if "filed_by" not in data:
        data["filed_by"] = str(current_user.id)
    return hr_grievance_service.create(org_id, data, current_user.id)

@er_router.get("/grievances/{grievance_id}", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def get_grievance(grievance_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_grievance_service.get_by_id(grievance_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found")
    return res

@er_router.get("/grievances", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def list_grievances(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_grievance_service.list(org_id, query)


# ----------------- ER CASES -----------------

@er_router.post("/cases", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee_relations:write")), Depends(EntitlementRequired("employee_relations"))])
async def create_er_case(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_er_case_service.create(org_id, data, current_user.id)

@er_router.get("/cases/{case_id}", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def get_er_case(case_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_er_case_service.get_by_id(case_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ER case not found")
    return res

@er_router.get("/cases", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def list_er_cases(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_er_case_service.list(org_id, query)

@er_router.post("/cases/{case_id}/transition", dependencies=[Depends(PermissionRequired("employee_relations:write")), Depends(EntitlementRequired("employee_relations"))])
async def transition_er_case(case_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "status" not in payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required field: status")
    try:
        return hr_er_case_service.transition_status(
            case_id, org_id, payload["status"], current_user.id, payload.get("resolution_summary")
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ----------------- DISCIPLINARY ACTIONS -----------------

@er_router.post("/disciplinary-actions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee_relations:write")), Depends(EntitlementRequired("employee_relations"))])
async def create_disciplinary_action(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "issued_by" not in data:
        data["issued_by"] = str(current_user.id)
    return hr_disciplinary_action_service.create(org_id, data, current_user.id)

@er_router.get("/disciplinary-actions/{action_id}", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def get_disciplinary_action(action_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_disciplinary_action_service.get_by_id(action_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disciplinary action not found")
    return res

@er_router.get("/disciplinary-actions", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def list_disciplinary_actions(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_disciplinary_action_service.list(org_id, query)


# ----------------- INVESTIGATION RECORDS -----------------

@er_router.post("/investigation-records", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee_relations:write")), Depends(EntitlementRequired("employee_relations"))])
async def create_investigation_record(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "recorded_by" not in data:
        data["recorded_by"] = str(current_user.id)
    return hr_investigation_record_service.create(org_id, data, current_user.id)

@er_router.get("/investigation-records/{record_id}", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def get_investigation_record(record_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_investigation_record_service.get_by_id(record_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Investigation record not found")
    return res

@er_router.get("/investigation-records", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def list_investigation_records(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_investigation_record_service.list(org_id, query)


# ----------------- UNION RELATIONS -----------------

@er_router.post("/union-relations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee_relations:write")), Depends(EntitlementRequired("employee_relations"))])
async def create_union_relations_record(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_union_relations_record_service.create(org_id, data, current_user.id)

@er_router.get("/union-relations/{record_id}", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def get_union_relations_record(record_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_union_relations_record_service.get_by_id(record_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Union relations record not found")
    return res

@er_router.get("/union-relations", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def list_union_relations_records(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_union_relations_record_service.list(org_id, query)


# ----------------- WHISTLEBLOWER REPORTS -----------------

@er_router.post("/whistleblower-reports", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee_relations:write")), Depends(EntitlementRequired("employee_relations"))])
async def create_whistleblower_report(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    # Whistleblower intake - supports anonymity preference at schema level
    if data.get("anonymity_requested"):
        # Filer requested to be anonymous: do not force employee_id
        if "filer_employee_id" in data:
            del data["filer_employee_id"]
    else:
        if "filer_employee_id" not in data:
            data["filer_employee_id"] = str(current_user.id)
    return hr_whistleblower_report_service.create(org_id, data, current_user.id)

@er_router.get("/whistleblower-reports/{report_id}", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def get_whistleblower_report(report_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_whistleblower_report_service.get_by_id(report_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Whistleblower report not found")
    return res

@er_router.get("/whistleblower-reports", dependencies=[Depends(PermissionRequired("employee_relations:read")), Depends(EntitlementRequired("employee_relations"))])
async def list_whistleblower_reports(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_whistleblower_report_service.list(org_id, query)


# ----------------- COMPLIANCE OBLIGATIONS -----------------

@compliance_router.post("/obligations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:write")), Depends(EntitlementRequired("compliance"))])
async def create_compliance_obligation(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_compliance_obligation_service.create(org_id, data, current_user.id)

@compliance_router.get("/obligations/{obligation_id}", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance"))])
async def get_compliance_obligation(obligation_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_compliance_obligation_service.get_by_id(obligation_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compliance obligation not found")
    return res

@compliance_router.get("/obligations", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance"))])
async def list_compliance_obligations(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_compliance_obligation_service.list(org_id, query)


# ----------------- COMPLIANCE COMPLETIONS -----------------

@compliance_router.post("/completions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:write")), Depends(EntitlementRequired("compliance"))])
async def create_compliance_completion(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "completed_by" not in data:
        data["completed_by"] = str(current_user.id)
    return hr_compliance_completion_service.create(org_id, data, current_user.id)

@compliance_router.get("/completions/{completion_id}", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance"))])
async def get_compliance_completion(completion_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_compliance_completion_service.get_by_id(completion_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compliance completion not found")
    return res

@compliance_router.get("/completions", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance"))])
async def list_compliance_completions(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_compliance_completion_service.list(org_id, query)


# ----------------- PRIVACY REQUESTS -----------------

@compliance_router.post("/privacy-requests", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:write")), Depends(EntitlementRequired("compliance"))])
async def create_privacy_request(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "requested_by_or_subject" not in data:
        data["requested_by_or_subject"] = current_user.email
    return hr_eeo_privacy_request_service.create(org_id, data, current_user.id)

@compliance_router.get("/privacy-requests/{request_id}", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance"))])
async def get_privacy_request(request_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_eeo_privacy_request_service.get_by_id(request_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Privacy request not found")
    return res

@compliance_router.get("/privacy-requests", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance"))])
async def list_privacy_requests(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_eeo_privacy_request_service.list(org_id, query)

@compliance_router.post("/privacy-requests/{request_id}/fulfill", dependencies=[Depends(PermissionRequired("compliance:write")), Depends(EntitlementRequired("compliance"))])
async def fulfill_privacy_request(request_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    try:
        return hr_eeo_privacy_request_service.fulfill_request(request_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ----------------- WORK AUTHORIZATIONS -----------------

@compliance_router.post("/work-authorizations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:write")), Depends(EntitlementRequired("compliance"))])
async def create_work_authorization(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_work_authorization_record_service.create(org_id, data, current_user.id)

@compliance_router.get("/work-authorizations/{record_id}", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance"))])
async def get_work_authorization(record_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_work_authorization_record_service.get_by_id(record_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work authorization record not found")
    return res

@compliance_router.get("/work-authorizations", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("compliance"))])
async def list_work_authorizations(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_work_authorization_record_service.list(org_id, query)
