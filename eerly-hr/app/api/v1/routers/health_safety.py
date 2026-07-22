from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_safety_incident_service,
    hr_occupational_health_case_service,
    hr_rehab_case_service,
    hr_return_to_work_plan_service,
    hr_accommodation_request_service,
    hr_fitness_for_duty_certification_service,
    hr_workers_comp_claim_service,
    hr_ergonomic_assessment_request_service,
    hr_eap_referral_service
)

router = APIRouter(tags=["Health, Safety & Rehabilitation"])

def get_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Organization context required")
    return user.organization_id

# ----------------- SAFETY INCIDENTS -----------------

@router.post("/safety/incidents", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:incident_write")), Depends(EntitlementRequired("health_safety"))])
async def create_safety_incident(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_safety_incident_service.create(org_id, data, current_user.id)

@router.get("/safety/incidents/{incident_id}", dependencies=[Depends(PermissionRequired("health_safety:incident_read")), Depends(EntitlementRequired("health_safety"))])
async def get_safety_incident(incident_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_safety_incident_service.get_by_id(incident_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety incident not found")
    return res

@router.get("/safety/incidents", dependencies=[Depends(PermissionRequired("health_safety:incident_read")), Depends(EntitlementRequired("health_safety"))])
async def list_safety_incidents(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_safety_incident_service.list(org_id, query)

@router.put("/safety/incidents/{incident_id}", dependencies=[Depends(PermissionRequired("health_safety:incident_write")), Depends(EntitlementRequired("health_safety"))])
async def update_safety_incident(incident_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_safety_incident_service.update(incident_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety incident not found")
    return res

@router.delete("/safety/incidents/{incident_id}", dependencies=[Depends(PermissionRequired("health_safety:incident_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_safety_incident(incident_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_safety_incident_service.delete(incident_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety incident not found")
    return {"status": "deleted"}


# ----------------- OCCUPATIONAL HEALTH CASES -----------------

@router.post("/occupational-health/cases", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:case_write")), Depends(EntitlementRequired("health_safety"))])
async def create_occupational_health_case(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_occupational_health_case_service.create(org_id, data, current_user.id)

@router.get("/occupational-health/cases/{case_id}", dependencies=[Depends(PermissionRequired("health_safety:case_read")), Depends(EntitlementRequired("health_safety"))])
async def get_occupational_health_case(case_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_occupational_health_case_service.get_by_id(case_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occupational health case not found")
    return res

@router.get("/occupational-health/cases", dependencies=[Depends(PermissionRequired("health_safety:case_read")), Depends(EntitlementRequired("health_safety"))])
async def list_occupational_health_cases(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_occupational_health_case_service.list(org_id, query)

@router.put("/occupational-health/cases/{case_id}", dependencies=[Depends(PermissionRequired("health_safety:case_write")), Depends(EntitlementRequired("health_safety"))])
async def update_occupational_health_case(case_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_occupational_health_case_service.update(case_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occupational health case not found")
    return res

@router.delete("/occupational-health/cases/{case_id}", dependencies=[Depends(PermissionRequired("health_safety:case_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_occupational_health_case(case_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_occupational_health_case_service.delete(case_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occupational health case not found")
    return {"status": "deleted"}

@router.post("/occupational-health/cases/{case_id}/transition", dependencies=[Depends(PermissionRequired("health_safety:case_write")), Depends(EntitlementRequired("health_safety"))])
async def transition_occupational_health_case(case_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "status" not in payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required field: status")
    try:
        return hr_occupational_health_case_service.transition_status(case_id, org_id, payload["status"], current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ----------------- REHAB CASES -----------------

@router.post("/rehab/cases", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:rehab_write")), Depends(EntitlementRequired("health_safety"))])
async def create_rehab_case(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_rehab_case_service.create(org_id, data, current_user.id)

@router.get("/rehab/cases/{case_id}", dependencies=[Depends(PermissionRequired("health_safety:rehab_read")), Depends(EntitlementRequired("health_safety"))])
async def get_rehab_case(case_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_rehab_case_service.get_by_id(case_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rehab case not found")
    return res

@router.get("/rehab/cases", dependencies=[Depends(PermissionRequired("health_safety:rehab_read")), Depends(EntitlementRequired("health_safety"))])
async def list_rehab_cases(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_rehab_case_service.list(org_id, query)

@router.put("/rehab/cases/{case_id}", dependencies=[Depends(PermissionRequired("health_safety:rehab_write")), Depends(EntitlementRequired("health_safety"))])
async def update_rehab_case(case_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_rehab_case_service.update(case_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rehab case not found")
    return res

@router.delete("/rehab/cases/{case_id}", dependencies=[Depends(PermissionRequired("health_safety:rehab_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_rehab_case(case_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_rehab_case_service.delete(case_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rehab case not found")
    return {"status": "deleted"}

@router.post("/rehab/cases/{case_id}/transition", dependencies=[Depends(PermissionRequired("health_safety:rehab_write")), Depends(EntitlementRequired("health_safety"))])
async def transition_rehab_case(case_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "status" not in payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required field: status")
    try:
        return hr_rehab_case_service.transition_status(case_id, org_id, payload["status"], current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ----------------- RETURN TO WORK PLANS -----------------

@router.post("/rehab/return-to-work-plans", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:rehab_write")), Depends(EntitlementRequired("health_safety"))])
async def create_return_to_work_plan(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_return_to_work_plan_service.create(org_id, data, current_user.id)

@router.get("/rehab/return-to-work-plans/{plan_id}", dependencies=[Depends(PermissionRequired("health_safety:rehab_read")), Depends(EntitlementRequired("health_safety"))])
async def get_return_to_work_plan(plan_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_return_to_work_plan_service.get_by_id(plan_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Return to work plan not found")
    return res

@router.get("/rehab/return-to-work-plans", dependencies=[Depends(PermissionRequired("health_safety:rehab_read")), Depends(EntitlementRequired("health_safety"))])
async def list_return_to_work_plans(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_return_to_work_plan_service.list(org_id, query)

@router.put("/rehab/return-to-work-plans/{plan_id}", dependencies=[Depends(PermissionRequired("health_safety:rehab_write")), Depends(EntitlementRequired("health_safety"))])
async def update_return_to_work_plan(plan_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_return_to_work_plan_service.update(plan_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Return to work plan not found")
    return res

@router.delete("/rehab/return-to-work-plans/{plan_id}", dependencies=[Depends(PermissionRequired("health_safety:rehab_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_return_to_work_plan(plan_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_return_to_work_plan_service.delete(plan_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Return to work plan not found")
    return {"status": "deleted"}

@router.post("/rehab/return-to-work-plans/{plan_id}/progress", dependencies=[Depends(PermissionRequired("health_safety:rehab_write")), Depends(EntitlementRequired("health_safety"))])
async def progress_return_to_work_plan(plan_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "next_stage" not in payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required field: next_stage")
    try:
        return hr_return_to_work_plan_service.progress_stage(plan_id, org_id, int(payload["next_stage"]), current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ----------------- ACCOMMODATIONS -----------------

@router.post("/accommodations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:accommodation_write")), Depends(EntitlementRequired("health_safety"))])
async def create_accommodation_request(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_accommodation_request_service.create(org_id, data, current_user.id)

@router.get("/accommodations/{req_id}", dependencies=[Depends(PermissionRequired("health_safety:accommodation_read")), Depends(EntitlementRequired("health_safety"))])
async def get_accommodation_request(req_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_accommodation_request_service.get_by_id(req_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Accommodation request not found")
    return res

@router.get("/accommodations", dependencies=[Depends(PermissionRequired("health_safety:accommodation_read")), Depends(EntitlementRequired("health_safety"))])
async def list_accommodation_requests(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_accommodation_request_service.list(org_id, query)

@router.put("/accommodations/{req_id}", dependencies=[Depends(PermissionRequired("health_safety:accommodation_write")), Depends(EntitlementRequired("health_safety"))])
async def update_accommodation_request(req_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_accommodation_request_service.update(req_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Accommodation request not found")
    return res

@router.delete("/accommodations/{req_id}", dependencies=[Depends(PermissionRequired("health_safety:accommodation_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_accommodation_request(req_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_accommodation_request_service.delete(req_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Accommodation request not found")
    return {"status": "deleted"}


# ----------------- FITNESS FOR DUTY CERTIFICATIONS -----------------

@router.post("/fitness-certifications", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:cert_write")), Depends(EntitlementRequired("health_safety"))])
async def create_fitness_certification(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_fitness_for_duty_certification_service.create(org_id, data, current_user.id)

@router.get("/fitness-certifications/{cert_id}", dependencies=[Depends(PermissionRequired("health_safety:cert_read")), Depends(EntitlementRequired("health_safety"))])
async def get_fitness_certification(cert_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_fitness_for_duty_certification_service.get_by_id(cert_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fitness certification not found")
    return res

@router.get("/fitness-certifications", dependencies=[Depends(PermissionRequired("health_safety:cert_read")), Depends(EntitlementRequired("health_safety"))])
async def list_fitness_certifications(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_fitness_for_duty_certification_service.list(org_id, query)

@router.put("/fitness-certifications/{cert_id}", dependencies=[Depends(PermissionRequired("health_safety:cert_write")), Depends(EntitlementRequired("health_safety"))])
async def update_fitness_certification(cert_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_fitness_for_duty_certification_service.update(cert_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fitness certification not found")
    return res

@router.delete("/fitness-certifications/{cert_id}", dependencies=[Depends(PermissionRequired("health_safety:cert_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_fitness_certification(cert_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_fitness_for_duty_certification_service.delete(cert_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fitness certification not found")
    return {"status": "deleted"}


# ----------------- WORKERS COMP CLAIMS -----------------

@router.post("/workers-comp/claims", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:comp_write")), Depends(EntitlementRequired("health_safety"))])
async def create_workers_comp_claim(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_workers_comp_claim_service.create(org_id, data, current_user.id)

@router.get("/workers-comp/claims/{claim_id}", dependencies=[Depends(PermissionRequired("health_safety:comp_read")), Depends(EntitlementRequired("health_safety"))])
async def get_workers_comp_claim(claim_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_workers_comp_claim_service.get_by_id(claim_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workers comp claim not found")
    return res

@router.get("/workers-comp/claims", dependencies=[Depends(PermissionRequired("health_safety:comp_read")), Depends(EntitlementRequired("health_safety"))])
async def list_workers_comp_claims(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_workers_comp_claim_service.list(org_id, query)

@router.put("/workers-comp/claims/{claim_id}", dependencies=[Depends(PermissionRequired("health_safety:comp_write")), Depends(EntitlementRequired("health_safety"))])
async def update_workers_comp_claim(claim_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_workers_comp_claim_service.update(claim_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workers comp claim not found")
    return res

@router.delete("/workers-comp/claims/{claim_id}", dependencies=[Depends(PermissionRequired("health_safety:comp_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_workers_comp_claim(claim_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_workers_comp_claim_service.delete(claim_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workers comp claim not found")
    return {"status": "deleted"}

@router.post("/workers-comp/claims/{claim_id}/transition", dependencies=[Depends(PermissionRequired("health_safety:comp_write")), Depends(EntitlementRequired("health_safety"))])
async def transition_workers_comp_claim(claim_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    if "status" not in payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required field: status")
    try:
        return hr_workers_comp_claim_service.transition_status(claim_id, org_id, payload["status"], current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ----------------- ERGONOMIC ASSESSMENTS -----------------

@router.post("/ergonomic-assessments", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:ergo_write")), Depends(EntitlementRequired("health_safety"))])
async def create_ergonomic_assessment(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_ergonomic_assessment_request_service.create(org_id, data, current_user.id)

@router.get("/ergonomic-assessments/{req_id}", dependencies=[Depends(PermissionRequired("health_safety:ergo_read")), Depends(EntitlementRequired("health_safety"))])
async def get_ergonomic_assessment(req_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_ergonomic_assessment_request_service.get_by_id(req_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ergonomic assessment not found")
    return res

@router.get("/ergonomic-assessments", dependencies=[Depends(PermissionRequired("health_safety:ergo_read")), Depends(EntitlementRequired("health_safety"))])
async def list_ergonomic_assessments(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_ergonomic_assessment_request_service.list(org_id, query)

@router.put("/ergonomic-assessments/{req_id}", dependencies=[Depends(PermissionRequired("health_safety:ergo_write")), Depends(EntitlementRequired("health_safety"))])
async def update_ergonomic_assessment(req_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_ergonomic_assessment_request_service.update(req_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ergonomic assessment not found")
    return res

@router.delete("/ergonomic-assessments/{req_id}", dependencies=[Depends(PermissionRequired("health_safety:ergo_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_ergonomic_assessment(req_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_ergonomic_assessment_request_service.delete(req_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ergonomic assessment not found")
    return {"status": "deleted"}


# ----------------- EAP REFERRALS -----------------

@router.post("/eap/referrals", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("health_safety:eap_write")), Depends(EntitlementRequired("health_safety"))])
async def create_eap_referral(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_eap_referral_service.create(org_id, data, current_user.id)

@router.get("/eap/referrals/{ref_id}", dependencies=[Depends(PermissionRequired("health_safety:eap_read")), Depends(EntitlementRequired("health_safety"))])
async def get_eap_referral(ref_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_eap_referral_service.get_by_id(ref_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="EAP referral not found")
    return res

@router.get("/eap/referrals", dependencies=[Depends(PermissionRequired("health_safety:eap_read")), Depends(EntitlementRequired("health_safety"))])
async def list_eap_referrals(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    return hr_eap_referral_service.list(org_id, query)

@router.put("/eap/referrals/{ref_id}", dependencies=[Depends(PermissionRequired("health_safety:eap_write")), Depends(EntitlementRequired("health_safety"))])
async def update_eap_referral(ref_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_eap_referral_service.update(ref_id, org_id, data, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="EAP referral not found")
    return res

@router.delete("/eap/referrals/{ref_id}", dependencies=[Depends(PermissionRequired("health_safety:eap_write")), Depends(EntitlementRequired("health_safety"))])
async def delete_eap_referral(ref_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_org_id(current_user)
    res = hr_eap_referral_service.delete(ref_id, org_id, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="EAP referral not found")
    return {"status": "deleted"}
