from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    asset_service,
    document_service,
    audit_log_service,
    notification_service
)

router = APIRouter(tags=["System & Asset Operations"])

# ----------------- ASSETS (Gated to Enterprise via 'assets') -----------------
@router.post("/assets", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("asset:create")), Depends(EntitlementRequired("assets"))])
async def create_asset(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return asset_service.create(current_user.organization_id, data, current_user.id)

@router.get("/assets/{asset_id}", dependencies=[Depends(PermissionRequired("asset:read")), Depends(EntitlementRequired("assets"))])
async def get_asset(asset_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = asset_service.get_by_id(asset_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return res

@router.get("/assets", dependencies=[Depends(PermissionRequired("asset:list")), Depends(EntitlementRequired("assets"))])
async def list_assets(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return asset_service.list(current_user.organization_id, query)


# ----------------- DOCUMENTS (Gated to Pro+ via 'documents') -----------------
@router.post("/documents", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("document:create")), Depends(EntitlementRequired("documents"))])
async def create_document(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return document_service.create(current_user.organization_id, data, current_user.id)

@router.get("/documents/{doc_id}", dependencies=[Depends(PermissionRequired("document:read")), Depends(EntitlementRequired("documents"))])
async def get_document(doc_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = document_service.get_by_id(doc_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return res

@router.get("/documents", dependencies=[Depends(PermissionRequired("document:list")), Depends(EntitlementRequired("documents"))])
async def list_documents(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return document_service.list(current_user.organization_id, query)


# ----------------- AUDIT LOGS (Gated to Enterprise via 'audit_logs') -----------------
@router.get("/audit-logs/{log_id}", dependencies=[Depends(PermissionRequired("audit:read")), Depends(EntitlementRequired("audit_logs"))])
async def get_audit_log(log_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = audit_log_service.get_by_id(log_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit log not found")
    return res

@router.get("/audit-logs", dependencies=[Depends(PermissionRequired("audit:list")), Depends(EntitlementRequired("audit_logs"))])
async def list_audit_logs(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return audit_log_service.list(current_user.organization_id, query)


# ----------------- NOTIFICATIONS (Gated to Pro+ via 'notifications') -----------------
@router.post("/notifications", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("notification:create")), Depends(EntitlementRequired("notifications"))])
async def create_notification(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return notification_service.create(current_user.organization_id, data, current_user.id)

@router.get("/notifications/{notif_id}", dependencies=[Depends(PermissionRequired("notification:read")), Depends(EntitlementRequired("notifications"))])
async def get_notification(notif_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = notification_service.get_by_id(notif_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return res

@router.get("/notifications", dependencies=[Depends(PermissionRequired("notification:list")), Depends(EntitlementRequired("notifications"))])
async def list_notifications(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return notification_service.list(current_user.organization_id, query)

@router.put("/notifications/{notif_id}/read", dependencies=[Depends(PermissionRequired("notification:update")), Depends(EntitlementRequired("notifications"))])
async def mark_notification_as_read(notif_id: UUID, current_user: Employee = Depends(get_current_user)):
    return {"success": notification_service.mark_as_read(notif_id, current_user.id, current_user.organization_id)}

# ----------------- AEGRA SCHEDULER & AI AGENT ENDPOINTS -----------------
@router.post("/system/jobs/{job_name}/trigger", status_code=status.HTTP_200_OK)
async def trigger_background_job(job_name: str, current_user: Employee = Depends(get_current_user)):
    """Triggers an Aegra scheduled task manually and returns the outcome."""
    from app.ai.scheduler import run_job, JOBS
    if job_name not in JOBS:
        raise HTTPException(status_code=400, detail=f"Invalid job name. Choose from: {list(JOBS.keys())}")
    
    res = run_job(job_name)
    if res.get("status") == "failed":
        raise HTTPException(status_code=500, detail=res.get("error"))
    elif res.get("status") == "skipped":
        raise HTTPException(status_code=409, detail=res.get("message"))
    return res

@router.post("/ai/query", status_code=status.HTTP_200_OK)
async def aegra_ai_query(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    """Executes a natural language query against the Aegra LangGraph ReAct Agent."""
    query = payload.get("query")
    if not query:
        raise HTTPException(status_code=400, detail="Query string is required")
        
    history = payload.get("history") or payload.get("conversation_history")
    from app.ai.agent import aegra_agent
    return aegra_agent.process_query(query, current_user, conversation_history=history)
