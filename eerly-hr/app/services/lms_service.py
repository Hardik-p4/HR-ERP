from datetime import date, datetime, timezone, timedelta
from typing import List, Optional, Dict, Any
from uuid import UUID
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.database.models.lms import HRCourse, HRCourseEnrollment, HRCertification, HREmployeeCertification
from app.database.models.auth import Employee
from app.database.models.talent_lifecycle_compliance import HREmployeeSkill, HRSkill
from app.services.pipeline import execute_write_pipeline
from app.security.context import apply_employee_security_filter


def _get_actor(db: Session, organization_id: UUID, actor_id: Optional[UUID]) -> Employee:
    if actor_id:
        actor = db.query(Employee).filter(
            Employee.id == actor_id,
            Employee.organization_id == organization_id,
            Employee.is_deleted == False
        ).first()
        if actor:
            return actor
    return Employee(id=actor_id, organization_id=organization_id)


def create_course(
    db: Session,
    organization_id: UUID,
    title: str,
    category: str,
    duration: str,
    description: Optional[str] = None,
    is_mandatory: bool = False,
    delivery_mode: str = "E-Learning",
    content_reference: Optional[str] = None,
    skill_id: Optional[UUID] = None,
    actor_id: Optional[UUID] = None,
) -> HRCourse:
    actor = _get_actor(db, organization_id, actor_id)

    def repo_execution() -> HRCourse:
        course = HRCourse(
            organization_id=organization_id,
            title=title,
            description=description,
            category=category,
            is_mandatory=is_mandatory,
            duration=duration,
            delivery_mode=delivery_mode,
            content_reference=content_reference,
            skill_id=skill_id,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(course)
        db.flush()
        db.refresh(course)
        return course

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="CREATE_LMS_COURSE",
        audit_entity_name="HRCourse",
        domain_event_fn=lambda res: None,
    )


def list_courses(db: Session, organization_id: UUID) -> List[HRCourse]:
    return db.query(HRCourse).filter(
        HRCourse.organization_id == organization_id,
        HRCourse.is_deleted == False
    ).all()


def get_course(db: Session, organization_id: UUID, course_id: UUID) -> HRCourse:
    course = db.query(HRCourse).filter(
        HRCourse.id == course_id,
        HRCourse.organization_id == organization_id,
        HRCourse.is_deleted == False
    ).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


def create_certification(
    db: Session,
    organization_id: UUID,
    certification_name: str,
    issuing_body: str,
    validity_period_months: int = 12,
    related_course_id: Optional[UUID] = None,
    actor_id: Optional[UUID] = None,
) -> HRCertification:
    actor = _get_actor(db, organization_id, actor_id)

    def repo_execution() -> HRCertification:
        cert = HRCertification(
            organization_id=organization_id,
            certification_name=certification_name,
            issuing_body=issuing_body,
            validity_period_months=validity_period_months,
            related_course_id=related_course_id,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(cert)
        db.flush()
        db.refresh(cert)
        return cert

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="CREATE_LMS_CERTIFICATION",
        audit_entity_name="HRCertification",
        domain_event_fn=lambda res: None,
    )


def list_certifications(db: Session, organization_id: UUID) -> List[HRCertification]:
    return db.query(HRCertification).filter(
        HRCertification.organization_id == organization_id,
        HRCertification.is_deleted == False
    ).all()


def enroll_employee_in_course(
    db: Session,
    organization_id: UUID,
    course_id: UUID,
    employee_id: UUID,
    due_date: Optional[date] = None,
    actor_id: Optional[UUID] = None,
) -> HRCourseEnrollment:
    actor = _get_actor(db, organization_id, actor_id)

    course = get_course(db, organization_id, course_id)
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.organization_id == organization_id, Employee.is_deleted == False).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    existing = db.query(HRCourseEnrollment).filter(
        HRCourseEnrollment.course_id == course_id,
        HRCourseEnrollment.employee_id == employee_id,
        HRCourseEnrollment.organization_id == organization_id,
        HRCourseEnrollment.is_deleted == False
    ).first()
    if existing:
        return existing

    def repo_execution() -> HRCourseEnrollment:
        enrollment = HRCourseEnrollment(
            organization_id=organization_id,
            course_id=course_id,
            employee_id=employee_id,
            assigned_by=actor_id,
            due_date=due_date,
            status="Assigned",
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(enrollment)
        db.flush()
        db.refresh(enrollment)
        return enrollment

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="ENROLL_COURSE",
        audit_entity_name="HRCourseEnrollment",
        domain_event_fn=lambda res: None,
    )


def complete_course_enrollment(
    db: Session,
    organization_id: UUID,
    enrollment_id: UUID,
    actor_id: Optional[UUID] = None,
) -> HRCourseEnrollment:
    actor = _get_actor(db, organization_id, actor_id)

    enrollment = db.query(HRCourseEnrollment).filter(
        HRCourseEnrollment.id == enrollment_id,
        HRCourseEnrollment.organization_id == organization_id,
        HRCourseEnrollment.is_deleted == False
    ).first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Course enrollment not found")

    now = datetime.now(timezone.utc)

    def repo_execution() -> HRCourseEnrollment:
        enrollment.completed_at = now
        enrollment.status = "Completed"
        enrollment.updated_by = actor_id

        # Update skill linkage if skill_id exists on course
        course = db.query(HRCourse).filter(HRCourse.id == enrollment.course_id).first()
        if course and course.skill_id:
            existing_skill = db.query(HREmployeeSkill).filter(
                HREmployeeSkill.employee_id == enrollment.employee_id,
                HREmployeeSkill.skill_id == course.skill_id,
                HREmployeeSkill.organization_id == organization_id,
                HREmployeeSkill.is_deleted == False
            ).first()
            if existing_skill:
                existing_skill.proficiency_level = "Proficient"
            else:
                emp_skill = HREmployeeSkill(
                    organization_id=organization_id,
                    employee_id=enrollment.employee_id,
                    skill_id=course.skill_id,
                    proficiency_level="Proficient"
                )
                db.add(emp_skill)

        db.flush()
        db.refresh(enrollment)
        return enrollment

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="COMPLETE_COURSE_ENROLLMENT",
        audit_entity_name="HRCourseEnrollment",
        domain_event_fn=lambda res: None,
    )


def issue_employee_certification(
    db: Session,
    organization_id: UUID,
    employee_id: UUID,
    certification_id: UUID,
    issued_at: Optional[date] = None,
    actor_id: Optional[UUID] = None,
) -> HREmployeeCertification:
    actor = _get_actor(db, organization_id, actor_id)

    cert = db.query(HRCertification).filter(
        HRCertification.id == certification_id,
        HRCertification.organization_id == organization_id,
        HRCertification.is_deleted == False
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certification definition not found")

    if not issued_at:
        issued_at = date.today()

    expires_at = issued_at + timedelta(days=int(cert.validity_period_months * 30.4375))

    def repo_execution() -> HREmployeeCertification:
        emp_cert = HREmployeeCertification(
            organization_id=organization_id,
            employee_id=employee_id,
            certification_id=certification_id,
            issued_at=issued_at,
            expires_at=expires_at,
            status="Active",
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(emp_cert)
        db.flush()
        db.refresh(emp_cert)
        return emp_cert

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="ISSUE_EMPLOYEE_CERTIFICATION",
        audit_entity_name="HREmployeeCertification",
        domain_event_fn=lambda res: None,
    )


def renew_employee_certification(
    db: Session,
    organization_id: UUID,
    employee_certification_id: UUID,
    renewed_at: Optional[date] = None,
    actor_id: Optional[UUID] = None,
) -> HREmployeeCertification:
    actor = _get_actor(db, organization_id, actor_id)

    emp_cert = db.query(HREmployeeCertification).filter(
        HREmployeeCertification.id == employee_certification_id,
        HREmployeeCertification.organization_id == organization_id,
        HREmployeeCertification.is_deleted == False
    ).first()
    if not emp_cert:
        raise HTTPException(status_code=404, detail="Employee certification not found")

    cert = db.query(HRCertification).filter(HRCertification.id == emp_cert.certification_id).first()
    if not renewed_at:
        renewed_at = date.today()

    expires_at = renewed_at + timedelta(days=int(cert.validity_period_months * 30.4375))

    def repo_execution() -> HREmployeeCertification:
        emp_cert.issued_at = renewed_at
        emp_cert.expires_at = expires_at
        emp_cert.status = "Active"
        emp_cert.updated_by = actor_id
        db.flush()
        db.refresh(emp_cert)
        return emp_cert

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="RENEW_EMPLOYEE_CERTIFICATION",
        audit_entity_name="HREmployeeCertification",
        domain_event_fn=lambda res: None,
    )


def get_mandatory_training_compliance_report(
    db: Session,
    organization_id: UUID,
    current_user: Employee,
) -> List[Dict[str, Any]]:
    mandatory_courses = db.query(HRCourse).filter(
        HRCourse.organization_id == organization_id,
        HRCourse.is_mandatory == True,
        HRCourse.is_deleted == False
    ).all()

    today = date.today()
    report = []

    for course in mandatory_courses:
        enrollments = db.query(HRCourseEnrollment).filter(
            HRCourseEnrollment.course_id == course.id,
            HRCourseEnrollment.organization_id == organization_id,
            HRCourseEnrollment.is_deleted == False
        ).all()

        completed_count = sum(1 for e in enrollments if e.status == "Completed")
        overdue_count = sum(1 for e in enrollments if e.completed_at is None and e.due_date and e.due_date < today)
        pending_count = sum(1 for e in enrollments if e.completed_at is None and (not e.due_date or e.due_date >= today))

        report.append({
            "course_id": str(course.id),
            "course_title": course.title,
            "total_assigned": len(enrollments),
            "completed_count": completed_count,
            "overdue_count": overdue_count,
            "pending_count": pending_count,
            "compliance_pct": round((completed_count / len(enrollments) * 100), 2) if len(enrollments) > 0 else 100.0
        })

    return report
