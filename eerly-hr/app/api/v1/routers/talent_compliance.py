from fastapi import APIRouter, Depends, status, HTTPException, Query
from uuid import UUID
from typing import Dict, Any, List, Optional
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_posh_committee_member_service,
    hr_posh_complaint_service,
    hr_posh_annual_training_service,
    hr_contract_labour_engagement_service,
    hr_dpdp_consent_record_service,
    hr_dpdp_breach_log_service,
    hr_job_grade_service,
    hr_job_family_service,
    hr_skill_service,
    hr_designation_skill_service,
    hr_employee_skill_service,
    hr_background_verification_check_service,
)

router = APIRouter(tags=["Talent Compliance & Architecture"])

# ----------------- POSH COMMITTEE MEMBERS -----------------

@router.post("/compliance/posh/committee", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("talent_compliance"))])
async def create_committee_member(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_posh_committee_member_service.create(current_user.organization_id, data, current_user.id)

@router.get("/compliance/posh/committee", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_committee_members(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_posh_committee_member_service.list(current_user.organization_id, query)


# ----------------- POSH COMPLAINTS -----------------

@router.post("/compliance/posh/complaints", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("talent_compliance"))])
async def create_posh_complaint(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    # Calculate inquiry deadline (90 days) inside the service or here
    return hr_posh_complaint_service.create_complaint(current_user.organization_id, data, current_user.id)

@router.get("/compliance/posh/complaints", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_posh_complaints(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_posh_complaint_service.list(current_user.organization_id, query)

@router.get("/compliance/posh/complaints/{complaint_id}", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("talent_compliance"))])
async def get_posh_complaint(complaint_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = hr_posh_complaint_service.get_by_id(complaint_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="POSH Complaint not found")
    return res

@router.post("/compliance/posh/complaints/{complaint_id}/assign", dependencies=[Depends(PermissionRequired("compliance:update")), Depends(EntitlementRequired("talent_compliance"))])
async def assign_inquiry_committee(complaint_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    # data has "employee_ids": List of employee UUIDs
    employee_ids = data.get("employee_ids", [])
    res = hr_posh_complaint_service.assign_committee(complaint_id, employee_ids, current_user.organization_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="POSH Complaint not found")
    return res


# ----------------- POSH ANNUAL TRAININGS -----------------

@router.post("/compliance/posh/annual-trainings", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("talent_compliance"))])
async def create_posh_annual_training(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_posh_annual_training_service.create(current_user.organization_id, data, current_user.id)

@router.get("/compliance/posh/annual-trainings", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_posh_annual_trainings(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_posh_annual_training_service.list(current_user.organization_id, query)


# ----------------- CLRA ENGAGEMENTS -----------------

@router.post("/compliance/clra/engagements", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("talent_compliance"))])
async def create_clra_engagement(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_contract_labour_engagement_service.create(current_user.organization_id, data, current_user.id)

@router.get("/compliance/clra/engagements", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_clra_engagements(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_contract_labour_engagement_service.list(current_user.organization_id, query)


# ----------------- DPDP CONSENT RECORDS -----------------

@router.post("/compliance/dpdp/consents", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("talent_compliance"))])
async def log_dpdp_consent(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_dpdp_consent_record_service.create(current_user.organization_id, data, current_user.id)

@router.get("/compliance/dpdp/consents", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_dpdp_consents(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_dpdp_consent_record_service.list(current_user.organization_id, query)

@router.post("/compliance/dpdp/consents/{consent_id}/withdraw", dependencies=[Depends(PermissionRequired("compliance:update")), Depends(EntitlementRequired("talent_compliance"))])
async def withdraw_dpdp_consent(consent_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = hr_dpdp_consent_record_service.withdraw_consent(consent_id, current_user.organization_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent record not found")
    return res


# ----------------- DPDP BREACH LOG -----------------

@router.post("/compliance/dpdp/breaches", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("talent_compliance"))])
async def log_dpdp_breach(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_dpdp_breach_log_service.create(current_user.organization_id, data, current_user.id)

@router.get("/compliance/dpdp/breaches", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_dpdp_breaches(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_dpdp_breach_log_service.list(current_user.organization_id, query)


# ----------------- JOB GRADES -----------------

@router.post("/job-grades", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("job_architecture"))])
async def create_job_grade(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_job_grade_service.create(current_user.organization_id, data, current_user.id)

@router.get("/job-grades", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("job_architecture"))])
async def list_job_grades(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_job_grade_service.list(current_user.organization_id, query)


# ----------------- JOB FAMILIES -----------------

@router.post("/job-families", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("job_architecture"))])
async def create_job_family(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_job_family_service.create(current_user.organization_id, data, current_user.id)

@router.get("/job-families", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("job_architecture"))])
async def list_job_families(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_job_family_service.list(current_user.organization_id, query)


# ----------------- SKILLS DICTIONARY -----------------

@router.post("/skills", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("job_architecture"))])
async def create_skill(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_skill_service.create(current_user.organization_id, data, current_user.id)

@router.get("/skills", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("job_architecture"))])
async def list_skills(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_skill_service.list(current_user.organization_id, query)


# ----------------- EMPLOYEE SKILLS -----------------

@router.post("/employees/{employee_id}/skills", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("job_architecture"))])
async def create_employee_skill(employee_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    data = data.copy()
    data["employee_id"] = str(employee_id)
    return hr_employee_skill_service.create(current_user.organization_id, data, current_user.id)

@router.get("/employees/{employee_id}/skills", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("job_architecture"))])
async def list_employee_skills(employee_id: UUID, query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    from app.services.stubs import employee_service
    emp = employee_service.get_by_id(employee_id, current_user.organization_id)
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    # Filter by employee_id inside service stub
    query = QueryParams(page=query.page, limit=query.limit, sort_by=query.sort_by, sort_order=query.sort_order, search=query.search)
    res = hr_employee_skill_service.list(current_user.organization_id, query)
    return [r for r in res["items"] if UUID(r["employee_id"]) == employee_id]


# ----------------- BACKGROUND VERIFICATION CHECKS -----------------

@router.post("/compliance/bgv/checks", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("compliance:create")), Depends(EntitlementRequired("talent_compliance"))])
async def create_bgv_check(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_background_verification_check_service.create(current_user.organization_id, data, current_user.id)

@router.get("/compliance/bgv/checks", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("talent_compliance"))])
async def list_bgv_checks(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_background_verification_check_service.list(current_user.organization_id, query)


# ----------------- JURISDICTION RESOLUTION PREVIEW -----------------

@router.get("/compliance/jurisdiction-preview", dependencies=[Depends(PermissionRequired("compliance:read")), Depends(EntitlementRequired("intelligence_layer"))])
async def preview_jurisdiction(
    legal_entity_id: Optional[UUID] = Query(None),
    work_location: Optional[str] = Query(None),
    current_user: Employee = Depends(get_current_user)
):
    from app.services.jurisdiction_resolver import jurisdiction_resolver
    from app.database.session.session import SessionLocal
    with SessionLocal() as db:
        return jurisdiction_resolver.resolve_entity_jurisdiction(
            db=db,
            organization_id=current_user.organization_id,
            legal_entity_id=legal_entity_id,
            work_location=work_location,
            as_of_date=date.today()
        )
