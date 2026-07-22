from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    hr_document_type_service,
    hr_document_service,
    hr_document_acknowledgment_service,
    hr_document_access_log_service
)

router = APIRouter(tags=["Document Management"])

# ----------------- DOCUMENT TYPES -----------------

@router.post("/documents/types", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("document:create")), Depends(EntitlementRequired("documents"))])
async def create_document_type(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return hr_document_type_service.create(current_user.organization_id, data, current_user.id)


@router.get("/documents/types/{type_id}", dependencies=[Depends(PermissionRequired("document:read")), Depends(EntitlementRequired("documents"))])
async def get_document_type(type_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = hr_document_type_service.get_by_id(type_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document type not found")
    return res


@router.get("/documents/types", dependencies=[Depends(PermissionRequired("document:list")), Depends(EntitlementRequired("documents"))])
async def list_document_types(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_document_type_service.list(current_user.organization_id, query)


# ----------------- DOCUMENTS -----------------

@router.post("/documents", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("document:create")), Depends(EntitlementRequired("documents"))])
async def create_document(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    # Fallback to legacy Document if document_type_id is not in payload
    if "document_type_id" not in data and "file_type" in data:
        from app.services.stubs import document_service
        return document_service.create(current_user.organization_id, data, current_user.id)

    name = data.get("name")
    document_type_id_str = data.get("document_type_id")
    employee_id_str = data.get("employee_id")
    confidentiality_tier = data.get("confidentiality_tier", "Internal")
    file_path = data.get("file_path")
    expiry_date_str = data.get("expiry_date")

    if not name or not document_type_id_str or not file_path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required fields: name, document_type_id, file_path")

    try:
        doc_type_uuid = UUID(document_type_id_str)
        emp_uuid = UUID(employee_id_str) if employee_id_str else None
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid UUID format")

    from datetime import date
    expiry_date = None
    if expiry_date_str:
        try:
            expiry_date = date.fromisoformat(expiry_date_str)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid expiry_date format, must be YYYY-MM-DD")

    return hr_document_service.create_document(
        organization_id=current_user.organization_id,
        name=name,
        document_type_id=doc_type_uuid,
        employee_id=emp_uuid,
        confidentiality_tier=confidentiality_tier,
        storage_key=file_path,
        expiry_date=expiry_date,
        created_by=current_user.id
    )


@router.post("/documents/{document_id}/versions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("document:create")), Depends(EntitlementRequired("documents"))])
async def upload_document_version(document_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    file_path = data.get("file_path")
    if not file_path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing file_path for new version")

    res = hr_document_service.upload_version(
        document_id=document_id,
        organization_id=current_user.organization_id,
        storage_key=file_path,
        uploaded_by=current_user.id
    )
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return res


@router.get("/documents/{document_id}", dependencies=[Depends(PermissionRequired("document:read")), Depends(EntitlementRequired("documents"))])
async def get_document(document_id: UUID, current_user: Employee = Depends(get_current_user)):
    # Try new HRDocument first
    res = hr_document_service.get_document_with_audit(document_id, current_user.organization_id, current_user.id)
    if res is not None:
        return res

    # Fallback to legacy Document
    from app.services.stubs import document_service
    res_legacy = document_service.get_by_id(document_id, current_user.organization_id)
    if res_legacy is not None:
        return res_legacy

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")


@router.get("/documents/{document_id}/versions/{version_number}", dependencies=[Depends(PermissionRequired("document:read")), Depends(EntitlementRequired("documents"))])
async def get_document_version(document_id: UUID, version_number: int, current_user: Employee = Depends(get_current_user)):
    res = hr_document_service.get_document_version_with_audit(document_id, version_number, current_user.organization_id, current_user.id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document version not found")
    return res


@router.get("/documents/{document_id}/versions", dependencies=[Depends(PermissionRequired("document:read")), Depends(EntitlementRequired("documents"))])
async def list_document_versions(document_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = hr_document_service.get_document_with_audit(document_id, current_user.organization_id, current_user.id)
    if res is None:
        from app.services.stubs import document_service
        res_legacy = document_service.get_by_id(document_id, current_user.organization_id)
        if res_legacy is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return hr_document_service.list_versions(document_id, current_user.organization_id)


@router.get("/documents", dependencies=[Depends(PermissionRequired("document:list")), Depends(EntitlementRequired("documents"))])
async def list_documents(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return hr_document_service.list(current_user.organization_id, query)


# ----------------- ACKNOWLEDGMENTS -----------------

@router.post("/documents/{document_id}/acknowledge", status_code=status.HTTP_200_OK, dependencies=[Depends(PermissionRequired("document:read")), Depends(EntitlementRequired("documents"))])
async def acknowledge_document(document_id: UUID, current_user: Employee = Depends(get_current_user)):
    try:
        res = hr_document_acknowledgment_service.acknowledge(document_id, current_user.id, current_user.organization_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return res


@router.get("/documents/{document_id}/acknowledgments", dependencies=[Depends(PermissionRequired("document:list")), Depends(EntitlementRequired("documents"))])
async def list_acknowledgment_status(document_id: UUID, current_user: Employee = Depends(get_current_user)):
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Admins only")

    res = hr_document_service.get_document_with_audit(document_id, current_user.organization_id, current_user.id)
    if res is None:
        from app.services.stubs import document_service
        res_legacy = document_service.get_by_id(document_id, current_user.organization_id)
        if res_legacy is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    return hr_document_acknowledgment_service.list_status(document_id, current_user.organization_id)
