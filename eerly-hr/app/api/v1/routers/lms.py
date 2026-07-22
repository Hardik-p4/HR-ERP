from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import date, datetime
from fastapi import APIRouter, Depends, Query, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database.session.session import get_db
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.database.models.auth import Employee
from app.services import lms_service

router = APIRouter(prefix="/lms", tags=["LMS & Certifications"])


class CourseCreatePayload(BaseModel):
    title: str
    category: str
    duration: str
    description: Optional[str] = None
    is_mandatory: bool = False
    delivery_mode: str = "E-Learning"
    content_reference: Optional[str] = None
    skill_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class CourseResponse(BaseModel):
    id: UUID
    organization_id: UUID
    title: str
    description: Optional[str] = None
    category: str
    is_mandatory: bool
    duration: str
    delivery_mode: str
    content_reference: Optional[str] = None
    skill_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class CourseEnrollPayload(BaseModel):
    employee_id: UUID
    due_date: Optional[date] = None

    model_config = ConfigDict(from_attributes=True)


class CourseEnrollmentResponse(BaseModel):
    id: UUID
    organization_id: UUID
    course_id: UUID
    employee_id: UUID
    assigned_by: Optional[UUID] = None
    assigned_at: datetime
    due_date: Optional[date] = None
    completed_at: Optional[datetime] = None
    status: str

    model_config = ConfigDict(from_attributes=True)


class CertificationCreatePayload(BaseModel):
    certification_name: str
    issuing_body: str
    validity_period_months: int = 12
    related_course_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class CertificationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    certification_name: str
    issuing_body: str
    validity_period_months: int
    related_course_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class EmployeeCertificationIssuePayload(BaseModel):
    employee_id: UUID
    certification_id: UUID
    issued_at: Optional[date] = None

    model_config = ConfigDict(from_attributes=True)


class EmployeeCertificationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    employee_id: UUID
    certification_id: UUID
    issued_at: date
    expires_at: date
    status: str

    model_config = ConfigDict(from_attributes=True)


@router.post("/courses", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreatePayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return lms_service.create_course(
        db=db,
        organization_id=current_user.organization_id,
        title=payload.title,
        category=payload.category,
        duration=payload.duration,
        description=payload.description,
        is_mandatory=payload.is_mandatory,
        delivery_mode=payload.delivery_mode,
        content_reference=payload.content_reference,
        skill_id=payload.skill_id,
        actor_id=current_user.id,
    )


@router.get("/courses", response_model=List[CourseResponse])
def list_courses(
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return lms_service.list_courses(db, current_user.organization_id)


@router.get("/courses/{course_id}", response_model=CourseResponse)
def get_course(
    course_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return lms_service.get_course(db, current_user.organization_id, course_id)


@router.post("/courses/{course_id}/enroll", response_model=CourseEnrollmentResponse, status_code=status.HTTP_201_CREATED)
def enroll_employee_in_course(
    course_id: UUID,
    payload: CourseEnrollPayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return lms_service.enroll_employee_in_course(
        db=db,
        organization_id=current_user.organization_id,
        course_id=course_id,
        employee_id=payload.employee_id,
        due_date=payload.due_date,
        actor_id=current_user.id,
    )


@router.post("/enrollments/{enrollment_id}/complete", response_model=CourseEnrollmentResponse)
def complete_course_enrollment(
    enrollment_id: UUID,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return lms_service.complete_course_enrollment(
        db=db,
        organization_id=current_user.organization_id,
        enrollment_id=enrollment_id,
        actor_id=current_user.id,
    )


@router.post("/certifications", response_model=CertificationResponse, status_code=status.HTTP_201_CREATED)
def create_certification(
    payload: CertificationCreatePayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return lms_service.create_certification(
        db=db,
        organization_id=current_user.organization_id,
        certification_name=payload.certification_name,
        issuing_body=payload.issuing_body,
        validity_period_months=payload.validity_period_months,
        related_course_id=payload.related_course_id,
        actor_id=current_user.id,
    )


@router.get("/certifications", response_model=List[CertificationResponse])
def list_certifications(
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return lms_service.list_certifications(db, current_user.organization_id)


@router.post("/employee-certifications", response_model=EmployeeCertificationResponse, status_code=status.HTTP_201_CREATED)
def issue_employee_certification(
    payload: EmployeeCertificationIssuePayload,
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return lms_service.issue_employee_certification(
        db=db,
        organization_id=current_user.organization_id,
        employee_id=payload.employee_id,
        certification_id=payload.certification_id,
        issued_at=payload.issued_at,
        actor_id=current_user.id,
    )


@router.put("/employee-certifications/{cert_id}/renew", response_model=EmployeeCertificationResponse)
def renew_employee_certification(
    cert_id: UUID,
    renewed_at: Optional[date] = Query(None),
    current_user: Employee = Depends(PermissionRequired("employee:write")),
    db: Session = Depends(get_db)
):
    return lms_service.renew_employee_certification(
        db=db,
        organization_id=current_user.organization_id,
        employee_certification_id=cert_id,
        renewed_at=renewed_at,
        actor_id=current_user.id,
    )


@router.get("/reports/mandatory-compliance")
def get_mandatory_compliance_report(
    current_user: Employee = Depends(PermissionRequired("employee:read")),
    db: Session = Depends(get_db)
):
    return lms_service.get_mandatory_training_compliance_report(db, current_user.organization_id, current_user)
