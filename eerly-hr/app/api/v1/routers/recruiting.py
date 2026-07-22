from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List, Optional
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_job_requisition_service,
    hr_job_posting_service,
    hr_pipeline_stage_service,
    hr_candidate_service,
    hr_interview_service,
    hr_interview_scorecard_service,
    hr_offer_service
)
from app.database.session.session import SessionLocal
from app.database.models.recruiting import HRPipelineStage, HRCandidate

router = APIRouter(tags=["Recruiting Management"])

def get_user_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User organization context missing"
        )
    return user.organization_id

# ----------------- REQUISITIONS -----------------

@router.post("/recruiting/requisitions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:create")), Depends(EntitlementRequired("recruiting"))])
async def create_requisition(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    # Automatically set requested_by to current user if not provided
    if "requested_by" not in data:
        data["requested_by"] = str(current_user.id)
    return hr_job_requisition_service.create(org_id, data, current_user.id)


@router.get("/recruiting/requisitions", dependencies=[Depends(PermissionRequired("recruiting:list")), Depends(EntitlementRequired("recruiting"))])
async def list_requisitions(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_job_requisition_service.list(org_id, query)


@router.get("/recruiting/requisitions/{requisition_id}", dependencies=[Depends(PermissionRequired("recruiting:read")), Depends(EntitlementRequired("recruiting"))])
async def get_requisition(requisition_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_job_requisition_service.get_by_id(requisition_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requisition not found")
    return res


@router.post("/recruiting/requisitions/{requisition_id}/approve", dependencies=[Depends(PermissionRequired("recruiting:approve")), Depends(EntitlementRequired("recruiting"))])
async def approve_requisition(requisition_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    status_val = data.get("status")
    if status_val not in ["Approved", "Rejected"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Status must be Approved or Rejected")
    try:
        return hr_job_requisition_service.approve(requisition_id, org_id, current_user.id, status_val)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

# ----------------- JOB POSTINGS -----------------

@router.post("/recruiting/postings", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:create")), Depends(EntitlementRequired("recruiting"))])
async def create_posting(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    # Requisition must be approved to create a posting
    req_id = UUID(data["requisition_id"]) if isinstance(data["requisition_id"], str) else data["requisition_id"]
    req = hr_job_requisition_service.get_by_id(req_id, org_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requisition not found")
    if req["status"] != "Approved":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requisition must be Approved before publishing posting")
    
    return hr_job_posting_service.create(org_id, data, current_user.id)


@router.get("/recruiting/postings", dependencies=[Depends(PermissionRequired("recruiting:list")), Depends(EntitlementRequired("recruiting"))])
async def list_postings(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_job_posting_service.list(org_id, query)


@router.get("/recruiting/postings/{posting_id}", dependencies=[Depends(PermissionRequired("recruiting:read")), Depends(EntitlementRequired("recruiting"))])
async def get_posting(posting_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_job_posting_service.get_by_id(posting_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found")
    return res

# ----------------- PIPELINE STAGES -----------------

@router.get("/recruiting/stages", dependencies=[Depends(PermissionRequired("recruiting:list")), Depends(EntitlementRequired("recruiting"))])
async def list_stages(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_pipeline_stage_service.list(org_id, query)

# ----------------- CANDIDATES -----------------

@router.post("/recruiting/candidates", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:create")), Depends(EntitlementRequired("recruiting"))])
async def create_candidate(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    
    # Eagerly ensure organization has stages seeded and retrieve default Applied stage
    hr_pipeline_stage_service.list(org_id, QueryParams(limit=1))
    
    with SessionLocal() as db:
        applied_stage = db.query(HRPipelineStage).filter(
            HRPipelineStage.organization_id == org_id,
            HRPipelineStage.stage_name == "Applied",
            HRPipelineStage.is_deleted == False
        ).first()
        if not applied_stage:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Default 'Applied' stage not configured")
        
        if "current_stage_id" not in data:
            data["current_stage_id"] = str(applied_stage.id)
            
    return hr_candidate_service.create(org_id, data, current_user.id)


@router.get("/recruiting/candidates", dependencies=[Depends(PermissionRequired("recruiting:list")), Depends(EntitlementRequired("recruiting"))])
async def list_candidates(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_candidate_service.list(org_id, query)


@router.get("/recruiting/candidates/{candidate_id}", dependencies=[Depends(PermissionRequired("recruiting:read")), Depends(EntitlementRequired("recruiting"))])
async def get_candidate(candidate_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_candidate_service.get_by_id(candidate_id, org_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")
    return res


@router.post("/recruiting/candidates/{candidate_id}/move", dependencies=[Depends(PermissionRequired("recruiting:update")), Depends(EntitlementRequired("recruiting"))])
async def move_candidate_stage(candidate_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    stage_id_str = data.get("stage_id")
    if not stage_id_str:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="stage_id is required")
    try:
        stage_id = UUID(stage_id_str)
        return hr_candidate_service.move_stage(candidate_id, org_id, stage_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

# ----------------- INTERVIEWS -----------------

@router.post("/recruiting/interviews", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:create")), Depends(EntitlementRequired("recruiting"))])
async def create_interview(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_interview_service.create(org_id, data, current_user.id)


@router.get("/recruiting/interviews", dependencies=[Depends(PermissionRequired("recruiting:list")), Depends(EntitlementRequired("recruiting"))])
async def list_interviews(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_interview_service.list(org_id, query)

# ----------------- SCORECARDS -----------------

@router.post("/recruiting/scorecards", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:scorecard")), Depends(EntitlementRequired("recruiting"))])
async def create_scorecard(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    # Ensure interviewer is set to current user
    data["interviewer_employee_id"] = str(current_user.id)
    return hr_interview_scorecard_service.create(org_id, data, current_user.id)


@router.get("/recruiting/scorecards", dependencies=[Depends(PermissionRequired("recruiting:scorecard")), Depends(EntitlementRequired("recruiting"))])
async def list_scorecards(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_interview_scorecard_service.list(org_id, query)

# ----------------- OFFERS -----------------

@router.post("/recruiting/offers", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:offer")), Depends(EntitlementRequired("recruiting"))])
async def create_offer(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_offer_service.create(org_id, data, current_user.id)


@router.get("/recruiting/offers", dependencies=[Depends(PermissionRequired("recruiting:offer")), Depends(EntitlementRequired("recruiting"))])
async def list_offers(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_offer_service.list(org_id, query)


@router.post("/recruiting/offers/{offer_id}/transition", dependencies=[Depends(PermissionRequired("recruiting:offer")), Depends(EntitlementRequired("recruiting"))])
async def transition_offer(offer_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    status_val = data.get("status")
    try:
        return hr_offer_service.transition_status(offer_id, org_id, current_user.id, status_val)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

# ----------------- HIRE CONVERSION -----------------

@router.post("/recruiting/candidates/{candidate_id}/convert", dependencies=[Depends(PermissionRequired("recruiting:update")), Depends(EntitlementRequired("recruiting"))])
async def convert_candidate(candidate_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_candidate_service.convert_to_employee(candidate_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

# ----------------- REFERRALS -----------------

@router.post("/recruiting/referrals", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("recruiting:refer")), Depends(EntitlementRequired("recruiting"))])
async def submit_referral(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    
    # Eagerly ensure organization has stages seeded and retrieve default Applied stage
    hr_pipeline_stage_service.list(org_id, QueryParams(limit=1))
    
    with SessionLocal() as db:
        applied_stage = db.query(HRPipelineStage).filter(
            HRPipelineStage.organization_id == org_id,
            HRPipelineStage.stage_name == "Applied",
            HRPipelineStage.is_deleted == False
        ).first()
        if not applied_stage:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Default 'Applied' stage not configured")
        
        # Populate candidate referral fields
        data["current_stage_id"] = str(applied_stage.id)
        data["referrer_id"] = str(current_user.id)
        data["referral_bonus_status"] = "Pending"
        
    return hr_candidate_service.create(org_id, data, current_user.id)


@router.get("/recruiting/referrals", dependencies=[Depends(PermissionRequired("recruiting:refer")), Depends(EntitlementRequired("recruiting"))])
async def list_referrals(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    # Returns all candidates referred by current user
    # In list query, we override/filter by referrer_id == current_user.id
    with SessionLocal() as db:
        # We can fetch candidates referred by user.
        # But wait! BaseServiceStub list takes QueryParams.
        # So we can query candidates referred by the user directly:
        q = db.query(HRCandidate).filter(
            HRCandidate.organization_id == org_id,
            HRCandidate.referrer_id == current_user.id,
            HRCandidate.is_deleted == False
        )
        total = q.count()
        items = q.offset((query.page - 1) * query.limit).limit(query.limit).all()
        
        # Format candidate details, hiding scorecards/offers
        return {
            "items": [
                {
                    "id": str(c.id),
                    "name": c.name,
                    "job_posting_id": str(c.job_posting_id),
                    "referral_bonus_status": c.referral_bonus_status,
                    "current_stage": c.current_stage.stage_name if c.current_stage else None
                }
                for c in items
            ],
            "total": total,
            "page": query.page,
            "limit": query.limit
        }
