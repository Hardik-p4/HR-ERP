from uuid import UUID, uuid4
from datetime import datetime, date, timezone, timedelta
from decimal import Decimal
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from app.database.session.session import SessionLocal
from app.utils.query import QueryParams
from app.security.audit.service import create_audit_entry
from app.domain.entities.exceptions import (
    BusinessRuleValidationException,
    EntityNotFoundException,
    DuplicateEntityException
)
import sqlalchemy as sa
from app.security.context import apply_employee_security_filter
from app.services.pipeline import execute_write_pipeline

# Import all SQLAlchemy models
from app.database.models.organization import Organization, Location, Holiday
from app.database.models.auth import Employee, Role, Permission
from app.database.models.hr import Department, Designation, Shift, Attendance, Leave
from app.database.models.talent import (
    Training,
    TrainingEnrollment,
    Performance,
    HRReviewCycle,
    HRGoal,
    HRFeedbackEntry,
    HRReviewInstance,
    HRReviewResponse,
    HRCalibrationAdjustment,
    HRPIP,
    HRPIPCheckin,
)
from app.database.models.operation import Asset, Document, AuditLog, Notification
from app.database.models.payroll import (
    HRSalaryStructure,
    HRStatutoryRule,
    HRTaxSlab,
    HRPayrollRun,
    HRPayslip,
    HRCompensationRevision,
    HRGarnishment
)
from app.database.models.document import (
    HRDocumentType,
    HRDocument,
    HRDocumentVersion,
    HRDocumentExpiryAlert,
    HRDocumentAcknowledgment,
    HRDocumentAccessLog
)
from app.database.models.expense import (
    HRTravelRequest,
    HRPerDiemPolicy,
    HRExpenseClaim,
    HRExpenseLineItem,
    HRExpensePolicyFlag,
    HRCorporateCardTransaction
)

from app.database.models.recruiting import (
    HRJobRequisition,
    HRJobPosting,
    HRPipelineStage,
    HRCandidate,
    HRCandidateStageHistory,
    HRInterview,
    HRInterviewScorecard,
    HROffer
)
from app.database.models.health_safety import (
    HRSafetyIncident,
    HROccupationalHealthCase,
    HRRehabCase,
    HRReturnToWorkPlan,
    HRAccommodationRequest,
    HRFitnessForDutyCertification,
    HRWorkersCompClaim,
    HRErgonomicAssessmentRequest,
    HREAPReferral
)
from app.database.models.employee_relations import (
    HRGrievance,
    HRERCase,
    HRDisciplinaryAction,
    HRInvestigationRecord,
    HRUnionRelationsRecord,
    HRWhistleblowerReport,
    HRComplianceObligation,
    HRComplianceCompletion,
    HREEOPrivacyRequest,
    HRWorkAuthorizationRecord,
)
from app.database.models.loa import (
    HRLoaCase,
    HRLoaDocumentation,
    HRLoaExtension,
)
from app.database.models.admin_config import (
    HRCustomFieldDefinition,
    HRCustomFieldValue,
    HRApprovalChainDefinition,
    HRIntegrationConfig,
)
from app.database.models.scale_features import (
    HRSalaryAdvanceRequest,
    HREarnedWageAccessRecord,
    HREmployeeLoan,
    HRWorkforceTransfer,
    HROrgUnitChange,
    HRAlumniRecord,
    HRInternalOpportunity,
    HRMarketplaceMatch,
)
from app.database.models.analytics_engagement_extensions import (
    HRSurveyDefinition,
    HRSurveyResponse,
    HRKudosRecord,
    HRHelpdeskTicket,
    HRVisaRecord,
    HRRelocationRequest,
    HRBenefitPlan,
    HRBenefitEnrollment,
    HRContingentWorker,
    HRStatementOfWork,
    HRFleetVehicle,
    HRFleetMaintenanceRecord,
)
from app.database.models.compliance_pack import (
    HRLegalEntity,
    HREmployeeStatutoryID,
    HRCompliancePack,
    HRPackStatutoryRule,
    HRPackLeaveType,
    HRPackFilingTemplate,
)

class BaseServiceStub:
    """Base class for services providing unified real database CRUD operations
    and audit trails.
    """
    def __init__(self, model_class, entity_name: str, permission_prefix: str, entitlement_name: str):
        self.model_class = model_class
        self.entity_name = entity_name
        self.permission_prefix = permission_prefix
        self.entitlement_name = entitlement_name

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            # 1. Input Validation
            if not data:
                raise ValueError("Data dictionary cannot be empty.")
                
            # 3. Duplicate Detection (Checked by unique name where applicable)
            if "name" in data and hasattr(self.model_class, "name"):
                existing = db.query(self.model_class).filter(
                    self.model_class.name == data["name"],
                    self.model_class.organization_id == organization_id,
                    self.model_class.is_deleted == False
                ).first()
                if existing:
                    raise DuplicateEntityException(f"{self.entity_name} with name '{data['name']}' already exists.")

            # 8. Repository Transaction (starts nested savepoint)
            db.begin_nested()
            try:
                obj = self.model_class(
                    organization_id=organization_id,
                    created_by=created_by,
                    updated_by=created_by,
                    **data
                )
                db.add(obj)
                db.flush()
                
                # 7. Audit Creation
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action=f"CREATE_{self.entity_name.upper()}",
                    entity_name=self.entity_name,
                    entity_id=obj.id,
                    new_values={"status": "created"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            return self._to_dict(obj)

    def get_by_id(self, entity_id: UUID, organization_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            if self.model_class == Organization:
                obj = db.query(self.model_class).filter(
                    self.model_class.id == entity_id,
                    self.model_class.is_deleted == False
                ).first()
            else:
                q = db.query(self.model_class).filter(
                    self.model_class.id == entity_id,
                    self.model_class.organization_id == organization_id,
                    self.model_class.is_deleted == False
                )
                q = apply_employee_security_filter(q, self.model_class)
                obj = q.first()
            if not obj:
                return None

            # Read-audit logging for sensitive health safety, employee relations, and helpdesk/survey models
            if self.model_class.__name__ in [
                "HROccupationalHealthCase", "HRRehabCase", "HREAPReferral",
                "HRGrievance", "HRERCase", "HRDisciplinaryAction", "HRInvestigationRecord", "HRWhistleblowerReport",
                "HRHelpdeskTicket", "HRSurveyResponse", "HREmployeeStatutoryID"
            ]:
                from app.security.context import current_user_ctx
                actor = current_user_ctx.get()
                actor_id = actor.id if actor else None
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action=f"READ_{self.entity_name.upper()}",
                    entity_name=self.entity_name,
                    entity_id=obj.id,
                    new_values={"status": "read_access"}
                )

            return self._to_dict(obj)

    def list(self, organization_id: UUID, query: QueryParams) -> Dict[str, Any]:
        with SessionLocal() as db:
            if self.model_class == Organization:
                q = db.query(self.model_class).filter(
                    self.model_class.is_deleted == False
                )
            else:
                q = db.query(self.model_class).filter(
                    self.model_class.organization_id == organization_id,
                    self.model_class.is_deleted == False
                )
                q = apply_employee_security_filter(q, self.model_class)
            
            # Simple ilike search if name is a column
            if query.search and hasattr(self.model_class, "name"):
                q = q.filter(self.model_class.name.ilike(f"%{query.search}%"))
                
            total = q.count()
            
            # Apply sorting
            if query.sort_by and hasattr(self.model_class, query.sort_by):
                col = getattr(self.model_class, query.sort_by)
                if query.sort_order.lower() == "desc":
                    q = q.order_by(col.desc())
                else:
                    q = q.order_by(col.asc())
            
            items = q.offset((query.page - 1) * query.limit).limit(query.limit).all()
            
            # Read-audit logging for sensitive health safety, employee relations, and helpdesk/survey models in bulk
            if items and self.model_class.__name__ in [
                "HROccupationalHealthCase", "HRRehabCase", "HREAPReferral",
                "HRGrievance", "HRERCase", "HRDisciplinaryAction", "HRInvestigationRecord", "HRWhistleblowerReport",
                "HRHelpdeskTicket", "HRSurveyResponse"
            ]:
                from app.security.context import current_user_ctx
                actor = current_user_ctx.get()
                actor_id = actor.id if actor else None
                for item in items:
                    create_audit_entry(
                        db=db,
                        organization_id=organization_id,
                        actor_id=actor_id,
                        action=f"READ_{self.entity_name.upper()}_LIST",
                        entity_name=self.entity_name,
                        entity_id=item.id,
                        new_values={"status": "read_access_list"}
                    )

            return {
                "items": [self._to_dict(item) for item in items],
                "total": total,
                "page": query.page,
                "limit": query.limit
            }

    def update(self, entity_id: UUID, organization_id: UUID, data: Dict[str, Any], updated_by: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(self.model_class).filter(
                self.model_class.id == entity_id,
                self.model_class.organization_id == organization_id,
                self.model_class.is_deleted == False
            )
            q = apply_employee_security_filter(q, self.model_class)
            obj = q.first()
            if not obj:
                return None
                
            db.begin_nested()
            try:
                for k, v in data.items():
                    setattr(obj, k, v)
                obj.touch(updated_by=updated_by)
                db.flush()
                
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=updated_by,
                    action=f"UPDATE_{self.entity_name.upper()}",
                    entity_name=self.entity_name,
                    entity_id=obj.id,
                    new_values={"status": "updated"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
                
            return self._to_dict(obj)

    def delete(self, entity_id: UUID, organization_id: UUID, deleted_by: UUID) -> bool:
        with SessionLocal() as db:
            q = db.query(self.model_class).filter(
                self.model_class.id == entity_id,
                self.model_class.organization_id == organization_id,
                self.model_class.is_deleted == False
            )
            q = apply_employee_security_filter(q, self.model_class)
            obj = q.first()
            if not obj:
                return False
                
            db.begin_nested()
            try:
                obj.delete(deleted_by=deleted_by)
                db.flush()
                
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=deleted_by,
                    action=f"DELETE_{self.entity_name.upper()}",
                    entity_name=self.entity_name,
                    entity_id=obj.id,
                    new_values={"status": "deleted"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return True

    def _to_dict(self, obj) -> Dict[str, Any]:
        """Converts model attributes to a standard dictionary representation."""
        res = {}
        for col in obj.__table__.columns:
            val = getattr(obj, col.name)
            if isinstance(val, UUID):
                val = str(val)
            elif isinstance(val, (datetime, date)):
                val = val.isoformat()
            elif isinstance(val, Decimal):
                val = str(val)
            res[col.name] = val
        return res


# Individual Services subclassing real CRUD base
class OrganizationServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Organization, "Organization", "org", "basic_hr")

class LocationServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Location, "Location", "location", "basic_hr")

class RoleServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Role, "Role", "role", "basic_hr")

class PermissionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Permission, "Permission", "permission", "basic_hr")

class EmployeeServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Employee, "Employee", "employee", "basic_hr")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        from app.services.commands.employee import employee_command_service
        from app.security.authentication.hash import hash_password
        
        password_hash = "pbkdf2_sha256_mock_hash"
        if data.get("password"):
            password_hash = hash_password(data.get("password"))
        elif data.get("password_hash"):
            password_hash = data.get("password_hash")

        with SessionLocal() as db:
            from app.database.repositories import employee_repo
            actor = employee_repo.get_by_id(db, created_by, organization_id)
            if not actor:
                from app.integrations.tasks import get_system_actor
                actor = get_system_actor()
                actor.organization_id = organization_id
                
            email = data.get("email")
            first_name = data.get("first_name")
            last_name = data.get("last_name")
            if not email or not isinstance(email, str):
                raise ValueError("Email must be a valid non-empty string.")
            if not first_name or not isinstance(first_name, str):
                raise ValueError("First name must be a valid non-empty string.")
            if not last_name or not isinstance(last_name, str):
                raise ValueError("Last name must be a valid non-empty string.")

            emp = employee_command_service.create_employee(
                db=db,
                actor=actor,
                email=email,
                password_hash=password_hash,
                first_name=first_name,
                last_name=last_name,
                department_id=UUID(data.get("department_id")) if isinstance(data.get("department_id"), str) else data.get("department_id"),
                designation_id=UUID(data.get("designation_id")) if isinstance(data.get("designation_id"), str) else data.get("designation_id"),
                location_id=UUID(data.get("location_id")) if isinstance(data.get("location_id"), str) else data.get("location_id"),
                shift_id=UUID(data.get("shift_id")) if isinstance(data.get("shift_id"), str) else data.get("shift_id")
            )
            
            # Associate role if specified
            role_name_req = data.get("role")
            if role_name_req:
                role_name = "Administrator" if role_name_req.lower() == "admin" else "Employee"
                from app.database.models.auth import Role, employee_roles
                role_obj = db.query(Role).filter(
                    Role.name == role_name,
                    Role.organization_id == organization_id,
                    Role.is_deleted == False
                ).first()
                if role_obj:
                    # Clean/insert role mapping
                    db.execute(employee_roles.delete().where(employee_roles.c.employee_id == emp.id))
                    db.execute(employee_roles.insert().values(
                        employee_id=emp.id,
                        role_id=role_obj.id,
                        organization_id=organization_id
                    ))
                    db.commit()
            
            # Re-fetch with roles to ensure response is clean
            emp = db.query(self.model_class).filter(self.model_class.id == emp.id).first()
            return self._to_dict(emp)

    def get_by_email(self, email: str, organization_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            obj = db.query(self.model_class).filter(
                self.model_class.email == email,
                self.model_class.organization_id == organization_id,
                self.model_class.is_deleted == False
            ).first()
            if not obj:
                return None
            return self._to_dict(obj)

class DepartmentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Department, "Department", "department", "basic_hr")

class DesignationServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Designation, "Designation", "designation", "basic_hr")

class ShiftServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Shift, "Shift", "shift", "basic_hr")

class AttendanceServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Attendance, "Attendance", "attendance", "attendance")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        from app.services.commands.attendance import attendance_command_service
        with SessionLocal() as db:
            from app.database.repositories import employee_repo
            actor = employee_repo.get_by_id(db, created_by, organization_id)
            if not actor:
                from app.integrations.tasks import get_system_actor
                actor = get_system_actor()
                actor.organization_id = organization_id
            
            clock_in_str = data.get("clock_in")
            clock_in = datetime.fromisoformat(clock_in_str.replace("Z", "+00:00")) if isinstance(clock_in_str, str) else clock_in_str
            if not clock_in:
                raise ValueError("clock_in is required.")
                
            clock_out_str = data.get("clock_out")
            clock_out = None
            if clock_out_str:
                clock_out = datetime.fromisoformat(clock_out_str.replace("Z", "+00:00")) if isinstance(clock_out_str, str) else clock_out_str
                
            emp_id_val = data.get("employee_id")
            if not emp_id_val:
                raise ValueError("employee_id is required.")
            employee_id = UUID(emp_id_val) if isinstance(emp_id_val, str) else emp_id_val

            attn = attendance_command_service.mark_attendance(
                db=db,
                actor=actor,
                employee_id=employee_id,
                attendance_date=date.fromisoformat(data.get("date")) if isinstance(data.get("date"), str) else data.get("date"),
                clock_in=clock_in,
                clock_out=clock_out
            )
            return self._to_dict(attn)

class HolidayServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Holiday, "Holiday", "holiday", "basic_hr")

class LeaveServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Leave, "Leave", "leave", "leaves")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        from app.services.commands.leave import leave_command_service
        with SessionLocal() as db:
            from app.database.repositories import employee_repo
            actor = employee_repo.get_by_id(db, created_by, organization_id)
            if not actor:
                from app.integrations.tasks import get_system_actor
                actor = get_system_actor()
                actor.organization_id = organization_id
            
            emp_id_val = data.get("employee_id")
            if not emp_id_val:
                raise ValueError("employee_id is required.")
            employee_id = UUID(emp_id_val) if isinstance(emp_id_val, str) else emp_id_val

            leave_type = data.get("leave_type")
            if not leave_type or not isinstance(leave_type, str):
                raise ValueError("leave_type must be a valid non-empty string.")

            leave = leave_command_service.request_leave(
                db=db,
                actor=actor,
                employee_id=employee_id,
                leave_type=leave_type,
                start_date=date.fromisoformat(data.get("start_date")) if isinstance(data.get("start_date"), str) else data.get("start_date"),
                end_date=date.fromisoformat(data.get("end_date")) if isinstance(data.get("end_date"), str) else data.get("end_date")
            )
            return self._to_dict(leave)

class TrainingServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Training, "Training", "training", "training")

class TrainingEnrollmentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(TrainingEnrollment, "TrainingEnrollment", "training_enrollment", "training")

class PerformanceServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Performance, "Performance", "performance", "performance")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        # For performance, standard creation creates it in Draft status
        with SessionLocal() as db:
            db.begin_nested()
            try:
                score_val = data.get("score", Decimal("0.00"))
                score = Decimal(str(score_val)) if score_val is not None else Decimal("0.00")
                obj = self.model_class(
                    organization_id=organization_id,
                    created_by=created_by,
                    updated_by=created_by,
                    employee_id=data.get("employee_id"),
                    reviewer_id=data.get("reviewer_id") or created_by,
                    review_date=date.fromisoformat(data.get("review_date")) if isinstance(data.get("review_date"), str) else date.today(),
                    score=score,
                    comments=data.get("comments", "Draft review initialized."),
                    status="Draft"
                )
                db.add(obj)
                db.flush()
                
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_PERFORMANCE_REVIEW",
                    entity_name="Performance",
                    entity_id=obj.id,
                    new_values={"status": "created"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(obj)

class AssetServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Asset, "Asset", "asset", "assets")

class DocumentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Document, "Document", "document", "documents")

class AuditLogServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(AuditLog, "AuditLog", "audit", "audit_logs")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        raise NotImplementedError("Audit logs are append-only and cannot be manually written via standard API.")

    def update(self, entity_id: UUID, organization_id: UUID, data: Dict[str, Any], updated_by: UUID) -> Optional[Dict[str, Any]]:
        raise NotImplementedError("Audit logs are immutable and cannot be updated.")

    def delete(self, entity_id: UUID, organization_id: UUID, deleted_by: UUID) -> bool:
        raise NotImplementedError("Audit logs cannot be deleted.")

class NotificationServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Notification, "Notification", "notification", "notifications")

    def mark_as_read(self, notification_id: UUID, employee_id: UUID, organization_id: UUID) -> bool:
        with SessionLocal() as db:
            obj = db.query(self.model_class).filter(
                self.model_class.id == notification_id,
                self.model_class.employee_id == employee_id,
                self.model_class.organization_id == organization_id,
                self.model_class.is_deleted == False
            ).first()
            if not obj:
                return False
            db.begin_nested()
            try:
                obj.is_read = True
                obj.read_at = datetime.now(timezone.utc)
                obj.touch()
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return True


class HRDocumentTypeServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRDocumentType, "HRDocumentType", "hr_document_type", "documents")


class HRDocumentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRDocument, "HRDocument", "document", "documents")

    def create_document(self, organization_id: UUID, name: str, document_type_id: UUID, employee_id: Optional[UUID], confidentiality_tier: str, storage_key: str, storage_backend: str = "local", file_metadata: Optional[Dict[str, Any]] = None, expiry_date: Optional[date] = None, created_by: Optional[UUID] = None) -> Dict[str, Any]:
        import sqlalchemy as sa
        with SessionLocal() as db:
            db.begin_nested()
            try:
                doc = HRDocument(
                    organization_id=organization_id,
                    name=name,
                    document_type_id=document_type_id,
                    employee_id=employee_id,
                    confidentiality_tier=confidentiality_tier,
                    expiry_date=expiry_date,
                    created_by=created_by,
                    updated_by=created_by
                )
                db.add(doc)
                db.flush()

                version = HRDocumentVersion(
                    organization_id=organization_id,
                    document_id=doc.id,
                    version_number=1,
                    storage_backend=storage_backend,
                    storage_key=storage_key,
                    file_metadata=file_metadata,
                    uploaded_by=created_by,
                    created_by=created_by,
                    updated_by=created_by
                )
                db.add(version)
                db.flush()

                doc.current_version_id = version.id
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_HR_DOCUMENT",
                    entity_name="HRDocument",
                    entity_id=doc.id,
                    new_values={"name": name, "version": 1}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            res = self.get_by_id(doc.id, organization_id)
            assert res is not None
            return res

    def upload_version(self, document_id: UUID, organization_id: UUID, storage_key: str, storage_backend: str = "local", file_metadata: Optional[Dict[str, Any]] = None, uploaded_by: Optional[UUID] = None) -> Optional[Dict[str, Any]]:
        import sqlalchemy as sa
        with SessionLocal() as db:
            q = db.query(HRDocument).filter(
                HRDocument.id == document_id,
                HRDocument.organization_id == organization_id,
                HRDocument.is_deleted == False
            )
            q = apply_employee_security_filter(q, HRDocument)
            doc = q.first()
            if not doc:
                return None

            db.begin_nested()
            try:
                max_ver = db.query(sa.func.max(HRDocumentVersion.version_number)).filter(
                    HRDocumentVersion.document_id == document_id,
                    HRDocumentVersion.is_deleted == False
                ).scalar() or 0

                new_ver_num = max_ver + 1

                version = HRDocumentVersion(
                    organization_id=organization_id,
                    document_id=document_id,
                    version_number=new_ver_num,
                    storage_backend=storage_backend,
                    storage_key=storage_key,
                    file_metadata=file_metadata,
                    uploaded_by=uploaded_by,
                    created_by=uploaded_by,
                    updated_by=uploaded_by
                )
                db.add(version)
                db.flush()

                doc.current_version_id = version.id
                doc.touch(updated_by=uploaded_by)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=uploaded_by,
                    action="UPLOAD_HR_DOCUMENT_VERSION",
                    entity_name="HRDocument",
                    entity_id=document_id,
                    new_values={"version": new_ver_num}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            return self.get_by_id(document_id, organization_id)

    def get_document_with_audit(self, document_id: UUID, organization_id: UUID, current_user_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(HRDocument).filter(
                HRDocument.id == document_id,
                HRDocument.organization_id == organization_id,
                HRDocument.is_deleted == False
            )
            q = apply_employee_security_filter(q, HRDocument)
            doc = q.first()
            if not doc:
                return None

            db.begin_nested()
            try:
                log_entry = HRDocumentAccessLog(
                    organization_id=organization_id,
                    employee_id=current_user_id,
                    document_id=doc.id,
                    version_id=doc.current_version_id,
                    action_type="view",
                    created_by=current_user_id,
                    updated_by=current_user_id
                )
                db.add(log_entry)
                db.commit()
            except Exception:
                db.rollback()

            return self._to_dict(doc)

    def get_document_version_with_audit(self, document_id: UUID, version_number: int, organization_id: UUID, current_user_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(HRDocument).filter(
                HRDocument.id == document_id,
                HRDocument.organization_id == organization_id,
                HRDocument.is_deleted == False
            )
            q = apply_employee_security_filter(q, HRDocument)
            doc = q.first()
            if not doc:
                return None

            version = db.query(HRDocumentVersion).filter(
                HRDocumentVersion.document_id == document_id,
                HRDocumentVersion.version_number == version_number,
                HRDocumentVersion.organization_id == organization_id,
                HRDocumentVersion.is_deleted == False
            ).first()
            if not version:
                return None

            db.begin_nested()
            try:
                log_entry = HRDocumentAccessLog(
                    organization_id=organization_id,
                    employee_id=current_user_id,
                    document_id=document_id,
                    version_id=version.id,
                    action_type="download",
                    created_by=current_user_id,
                    updated_by=current_user_id
                )
                db.add(log_entry)
                db.commit()
            except Exception:
                db.rollback()

            res = {}
            for col in version.__table__.columns:
                val = getattr(version, col.name)
                if isinstance(val, UUID):
                    val = str(val)
                elif isinstance(val, (datetime, date)):
                    val = val.isoformat()
                elif isinstance(val, Decimal):
                    val = str(val)
                res[col.name] = val
            return res

    def list_versions(self, document_id: UUID, organization_id: UUID) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(HRDocument).filter(
                HRDocument.id == document_id,
                HRDocument.organization_id == organization_id,
                HRDocument.is_deleted == False
            )
            q = apply_employee_security_filter(q, HRDocument)
            doc = q.first()
            if not doc:
                return []

            versions = db.query(HRDocumentVersion).filter(
                HRDocumentVersion.document_id == document_id,
                HRDocumentVersion.organization_id == organization_id,
                HRDocumentVersion.is_deleted == False
            ).order_by(HRDocumentVersion.version_number.asc()).all()

            result = []
            for v in versions:
                res = {}
                for col in v.__table__.columns:
                    val = getattr(v, col.name)
                    if isinstance(val, UUID):
                        val = str(val)
                    elif isinstance(val, (datetime, date)):
                        val = val.isoformat()
                    elif isinstance(val, Decimal):
                        val = str(val)
                    res[col.name] = val
                result.append(res)
            return result


class HRDocumentAcknowledgmentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRDocumentAcknowledgment, "HRDocumentAcknowledgment", "document", "documents")

    def acknowledge(self, document_id: UUID, employee_id: UUID, organization_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(HRDocument).filter(
                HRDocument.id == document_id,
                HRDocument.organization_id == organization_id,
                HRDocument.is_deleted == False
            )
            q = apply_employee_security_filter(q, HRDocument)
            doc = q.first()
            if not doc:
                return None

            doc_type = db.query(HRDocumentType).filter(
                HRDocumentType.id == doc.document_type_id,
                HRDocumentType.is_deleted == False
            ).first()
            if not doc_type or not doc_type.requires_acknowledgment:
                raise ValueError("This document type does not require acknowledgment.")

            db.begin_nested()
            try:
                ack = db.query(HRDocumentAcknowledgment).filter(
                    HRDocumentAcknowledgment.document_id == document_id,
                    HRDocumentAcknowledgment.employee_id == employee_id,
                    HRDocumentAcknowledgment.organization_id == organization_id,
                    HRDocumentAcknowledgment.is_deleted == False
                ).first()

                if ack:
                    if ack.acknowledged_at is None:
                        ack.acknowledged_at = datetime.now(timezone.utc)
                        ack.touch(updated_by=employee_id)
                        db.flush()
                else:
                    ack = HRDocumentAcknowledgment(
                        organization_id=organization_id,
                        document_id=document_id,
                        employee_id=employee_id,
                        acknowledged_at=datetime.now(timezone.utc),
                        created_by=employee_id,
                        updated_by=employee_id
                    )
                    db.add(ack)
                    db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=employee_id,
                    action="ACKNOWLEDGE_HR_DOCUMENT",
                    entity_name="HRDocumentAcknowledgment",
                    entity_id=ack.id,
                    new_values={"status": "acknowledged"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            return self._to_dict(ack)

    def list_status(self, document_id: UUID, organization_id: UUID) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            employees = db.query(Employee).filter(
                Employee.organization_id == organization_id,
                Employee.is_deleted == False
            ).all()

            acks = db.query(HRDocumentAcknowledgment).filter(
                HRDocumentAcknowledgment.document_id == document_id,
                HRDocumentAcknowledgment.organization_id == organization_id,
                HRDocumentAcknowledgment.is_deleted == False
            ).all()

            ack_map = {ack.employee_id: ack.acknowledged_at for ack in acks}

            result = []
            for emp in employees:
                ack_at = ack_map.get(emp.id)
                result.append({
                    "employee_id": str(emp.id),
                    "first_name": emp.first_name,
                    "last_name": emp.last_name,
                    "email": emp.email,
                    "acknowledged": ack_at is not None,
                    "acknowledged_at": ack_at.isoformat() if ack_at else None
                })
            return result


class HRDocumentAccessLogServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRDocumentAccessLog, "HRDocumentAccessLog", "document", "documents")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        raise NotImplementedError("Access logs are append-only.")

    def update(self, entity_id: UUID, organization_id: UUID, data: Dict[str, Any], updated_by: UUID) -> Optional[Dict[str, Any]]:
        raise NotImplementedError("Access logs are immutable.")

    def delete(self, entity_id: UUID, organization_id: UUID, deleted_by: UUID) -> bool:
        raise NotImplementedError("Access logs cannot be deleted.")


# Global instances of service stubs (now executing real database operations)
organization_service = OrganizationServiceStub()
location_service = LocationServiceStub()
role_service = RoleServiceStub()
permission_service = PermissionServiceStub()
employee_service = EmployeeServiceStub()
department_service = DepartmentServiceStub()
designation_service = DesignationServiceStub()
shift_service = ShiftServiceStub()
attendance_service = AttendanceServiceStub()
holiday_service = HolidayServiceStub()
leave_service = LeaveServiceStub()
training_service = TrainingServiceStub()
training_enrollment_service = TrainingEnrollmentServiceStub()
performance_service = PerformanceServiceStub()
asset_service = AssetServiceStub()
document_service = DocumentServiceStub()
audit_log_service = AuditLogServiceStub()
notification_service = NotificationServiceStub()

hr_document_type_service = HRDocumentTypeServiceStub()
hr_document_service = HRDocumentServiceStub()
hr_document_acknowledgment_service = HRDocumentAcknowledgmentServiceStub()
hr_document_access_log_service = HRDocumentAccessLogServiceStub()


class HRTravelRequestServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRTravelRequest, "HRTravelRequest", "travel_request", "travel_expenses")

    def create_request(self, organization_id: UUID, employee_id: UUID, destination: str, destination_tier: str, start_date: date, end_date: date, purpose: str, estimated_cost: Decimal, created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                req = HRTravelRequest(
                    organization_id=organization_id,
                    employee_id=employee_id,
                    destination=destination,
                    destination_tier=destination_tier,
                    start_date=start_date,
                    end_date=end_date,
                    purpose=purpose,
                    estimated_cost=estimated_cost,
                    status="Pending",
                    created_by=created_by,
                    updated_by=created_by
                )
                db.add(req)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_TRAVEL_REQUEST",
                    entity_name="HRTravelRequest",
                    entity_id=req.id,
                    new_values={"status": "Pending", "destination": destination, "estimated_cost": str(estimated_cost)}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(req)

    def approve_request(self, travel_id: UUID, organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                req = db.query(HRTravelRequest).filter(
                    HRTravelRequest.id == travel_id,
                    HRTravelRequest.organization_id == organization_id,
                    HRTravelRequest.is_deleted == False
                ).first()
                if not req:
                    return None
                if req.status != "Pending":
                    raise ValueError(f"Cannot approve travel request in status {req.status}")
                
                old_status = req.status
                req.status = "Approved"
                req.approved_by = actor_id
                req.touch(updated_by=actor_id)
                db.add(req)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="APPROVE_TRAVEL_REQUEST",
                    entity_name="HRTravelRequest",
                    entity_id=req.id,
                    old_values={"status": old_status},
                    new_values={"status": "Approved"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(req)

    def reject_request(self, travel_id: UUID, organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                req = db.query(HRTravelRequest).filter(
                    HRTravelRequest.id == travel_id,
                    HRTravelRequest.organization_id == organization_id,
                    HRTravelRequest.is_deleted == False
                ).first()
                if not req:
                    return None
                if req.status != "Pending":
                    raise ValueError(f"Cannot reject travel request in status {req.status}")
                
                old_status = req.status
                req.status = "Rejected"
                req.touch(updated_by=actor_id)
                db.add(req)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="REJECT_TRAVEL_REQUEST",
                    entity_name="HRTravelRequest",
                    entity_id=req.id,
                    old_values={"status": old_status},
                    new_values={"status": "Rejected"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(req)


class HRPerDiemPolicyServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPerDiemPolicy, "HRPerDiemPolicy", "per_diem_policy", "travel_expenses")


class HRExpenseClaimServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRExpenseClaim, "HRExpenseClaim", "expense_claim", "travel_expenses")

    def create_claim(self, organization_id: UUID, employee_id: UUID, travel_request_id: Optional[UUID], currency: str, line_items_data: List[Dict[str, Any]], created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                claim = HRExpenseClaim(
                    organization_id=organization_id,
                    employee_id=employee_id,
                    travel_request_id=travel_request_id,
                    status="Pending",
                    total_amount=Decimal("0.00"),
                    currency=currency,
                    created_by=created_by,
                    updated_by=created_by
                )
                db.add(claim)
                db.flush()

                total_base = Decimal("0.00")
                line_objs = []
                for item in line_items_data:
                    amt = Decimal(str(item["amount"]))
                    rate = Decimal(str(item.get("exchange_rate_used", "1.000000")))
                    converted = amt * rate
                    total_base += converted

                    line = HRExpenseLineItem(
                        organization_id=organization_id,
                        claim_id=claim.id,
                        category=item["category"],
                        description=item["description"],
                        amount=amt,
                        currency=item["currency"],
                        converted_base_amount=converted,
                        exchange_rate_used=rate,
                        expense_date=date.fromisoformat(item["expense_date"]) if isinstance(item["expense_date"], str) else item["expense_date"],
                        receipt_reference=UUID(item["receipt_reference"]) if item.get("receipt_reference") else None,
                        created_by=created_by,
                        updated_by=created_by
                    )
                    db.add(line)
                    line_objs.append(line)
                
                claim.total_amount = total_base
                claim.currency = "USD"
                db.flush()

                # Policy violations detection
                dest_tier = "Domestic"
                if travel_request_id:
                    tr = db.query(HRTravelRequest).filter(HRTravelRequest.id == travel_request_id).first()
                    if tr:
                        dest_tier = tr.destination_tier

                emp = db.query(Employee).filter(Employee.id == employee_id).first()
                daily_rate = None
                if emp and emp.designation_id:
                    pdp = db.query(HRPerDiemPolicy).filter(
                        HRPerDiemPolicy.designation_id == emp.designation_id,
                        HRPerDiemPolicy.destination_tier == dest_tier,
                        HRPerDiemPolicy.is_deleted == False
                    ).first()
                    if pdp:
                        daily_rate = pdp.daily_rate

                for line in line_objs:
                    # A. over_limit flag
                    if daily_rate is not None:
                        if line.converted_base_amount > daily_rate:
                            flag = HRExpensePolicyFlag(
                                organization_id=organization_id,
                                claim_id=claim.id,
                                line_item_id=line.id,
                                flag_type="over_limit",
                                resolved=False
                            )
                            db.add(flag)
                    
                    # B. missing_receipt flag (threshold: $50 USD equivalent)
                    if line.converted_base_amount > Decimal("50.00") and not line.receipt_reference:
                        flag = HRExpensePolicyFlag(
                            organization_id=organization_id,
                            claim_id=claim.id,
                            line_item_id=line.id,
                            flag_type="missing_receipt",
                            resolved=False
                        )
                        db.add(flag)
                    
                    # C. possible_duplicate heuristic
                    dup_window_start = line.expense_date - timedelta(days=2)
                    dup_window_end = line.expense_date + timedelta(days=2)
                    
                    existing_dup = db.query(HRExpenseLineItem).join(HRExpenseClaim).filter(
                        HRExpenseClaim.employee_id == employee_id,
                        HRExpenseClaim.id != claim.id,
                        HRExpenseLineItem.category == line.category,
                        HRExpenseLineItem.amount == line.amount,
                        HRExpenseLineItem.expense_date >= dup_window_start,
                        HRExpenseLineItem.expense_date <= dup_window_end,
                        HRExpenseLineItem.is_deleted == False,
                        HRExpenseClaim.is_deleted == False
                    ).first()
                    
                    if existing_dup:
                        flag = HRExpensePolicyFlag(
                            organization_id=organization_id,
                            claim_id=claim.id,
                            line_item_id=line.id,
                            flag_type="possible_duplicate",
                            resolved=False
                        )
                        db.add(flag)

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_EXPENSE_CLAIM",
                    entity_name="HRExpenseClaim",
                    entity_id=claim.id,
                    new_values={"status": "Pending", "total_amount": str(claim.total_amount)}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(claim)

    def approve_claim_by_manager(self, claim_id: UUID, organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                claim = db.query(HRExpenseClaim).filter(
                    HRExpenseClaim.id == claim_id,
                    HRExpenseClaim.organization_id == organization_id,
                    HRExpenseClaim.is_deleted == False
                ).first()
                if not claim:
                    return None
                if claim.status != "Pending":
                    raise ValueError(f"Cannot manager-approve claim in status {claim.status}")
                
                old_status = claim.status
                claim.status = "Approved"
                claim.approved_by = actor_id
                claim.touch(updated_by=actor_id)
                db.add(claim)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="APPROVE_EXPENSE_CLAIM_MANAGER",
                    entity_name="HRExpenseClaim",
                    entity_id=claim.id,
                    old_values={"status": old_status},
                    new_values={"status": "Approved"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(claim)

    def approve_claim_by_finance(self, claim_id: UUID, organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                claim = db.query(HRExpenseClaim).filter(
                    HRExpenseClaim.id == claim_id,
                    HRExpenseClaim.organization_id == organization_id,
                    HRExpenseClaim.is_deleted == False
                ).first()
                if not claim:
                    return None
                if claim.status != "Approved":
                    raise ValueError(f"Cannot finance-approve claim in status {claim.status}. Must be manager 'Approved'.")
                
                old_status = claim.status
                claim.status = "Finance-Approved"
                claim.finance_approved_by = actor_id
                claim.touch(updated_by=actor_id)
                db.add(claim)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="APPROVE_EXPENSE_CLAIM_FINANCE",
                    entity_name="HRExpenseClaim",
                    entity_id=claim.id,
                    old_values={"status": old_status},
                    new_values={"status": "Finance-Approved"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(claim)

    def reject_claim(self, claim_id: UUID, organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                claim = db.query(HRExpenseClaim).filter(
                    HRExpenseClaim.id == claim_id,
                    HRExpenseClaim.organization_id == organization_id,
                    HRExpenseClaim.is_deleted == False
                ).first()
                if not claim:
                    return None
                if claim.status not in ["Pending", "Approved"]:
                    raise ValueError(f"Cannot reject claim in status {claim.status}")
                
                old_status = claim.status
                claim.status = "Rejected"
                claim.touch(updated_by=actor_id)
                db.add(claim)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="REJECT_EXPENSE_CLAIM",
                    entity_name="HRExpenseClaim",
                    entity_id=claim.id,
                    old_values={"status": old_status},
                    new_values={"status": "Rejected"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(claim)

    def reimburse_claim(self, claim_id: UUID, organization_id: UUID, reimbursement_ref: str, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                claim = db.query(HRExpenseClaim).filter(
                    HRExpenseClaim.id == claim_id,
                    HRExpenseClaim.organization_id == organization_id,
                    HRExpenseClaim.is_deleted == False
                ).first()
                if not claim:
                    return None
                if claim.status != "Finance-Approved":
                    raise ValueError(f"Cannot mark claim as reimbursed unless in status Finance-Approved. Currently: {claim.status}")
                
                old_status = claim.status
                claim.status = "Reimbursed"
                claim.reimbursement_ref = reimbursement_ref
                claim.reimbursement_date = date.today()
                claim.touch(updated_by=actor_id)
                db.add(claim)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="REIMBURSE_EXPENSE_CLAIM",
                    entity_name="HRExpenseClaim",
                    entity_id=claim.id,
                    old_values={"status": old_status},
                    new_values={"status": "Reimbursed", "reference": reimbursement_ref}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(claim)

    def list_policy_flags(self, claim_id: UUID, organization_id: UUID) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            flags = db.query(HRExpensePolicyFlag).filter(
                HRExpensePolicyFlag.claim_id == claim_id,
                HRExpensePolicyFlag.organization_id == organization_id,
                HRExpensePolicyFlag.is_deleted == False
            ).all()
            return [self._to_dict(f) for f in flags]


class HRCorporateCardTransactionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRCorporateCardTransaction, "HRCorporateCardTransaction", "corporate_card_transaction", "travel_expenses")

    def match_transaction(self, transaction_id: UUID, claim_id: UUID, organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                tx = db.query(HRCorporateCardTransaction).filter(
                    HRCorporateCardTransaction.id == transaction_id,
                    HRCorporateCardTransaction.organization_id == organization_id,
                    HRCorporateCardTransaction.is_deleted == False
                ).first()
                if not tx:
                    return None
                
                tx.matched_claim_id = claim_id
                tx.touch(updated_by=actor_id)
                db.add(tx)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="MATCH_CARD_TRANSACTION",
                    entity_name="HRCorporateCardTransaction",
                    entity_id=tx.id,
                    new_values={"matched_claim_id": str(claim_id)}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(tx)




hr_travel_request_service = HRTravelRequestServiceStub()
hr_per_diem_policy_service = HRPerDiemPolicyServiceStub()
hr_expense_claim_service = HRExpenseClaimServiceStub()
hr_corporate_card_transaction_service = HRCorporateCardTransactionServiceStub()


class HRSalaryStructureServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRSalaryStructure, "HRSalaryStructure", "salary_structure", "payroll")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        from datetime import date
        eff_date_val = data.get("effective_date")
        if isinstance(eff_date_val, str):
            data = data.copy()
            data["effective_date"] = date.fromisoformat(eff_date_val)
        return super().create(organization_id, data, created_by)

    def get_by_employee_id(self, employee_id: UUID, organization_id: UUID, current_user_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            from sqlalchemy import select
            q = db.query(HRSalaryStructure).filter(
                HRSalaryStructure.employee_id == employee_id,
                HRSalaryStructure.organization_id == organization_id,
                HRSalaryStructure.is_deleted == False
            )
            # Exclude structures that are associated with unapproved revisions
            unapproved_ids = [r[0] for r in db.query(HRCompensationRevision.new_structure_id).filter(
                HRCompensationRevision.approval_status != "Approved",
                HRCompensationRevision.is_deleted == False
            ).all() if r[0] is not None]
            
            if unapproved_ids:
                q = q.filter(HRSalaryStructure.id.notin_(unapproved_ids))
                
            q = apply_employee_security_filter(q, HRSalaryStructure)
            
            # Sort by effective date descending to get the latest active
            struct = q.order_by(HRSalaryStructure.effective_date.desc()).first()
            if not struct:
                return None

            db.begin_nested()
            try:
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=current_user_id,
                    action="VIEW_SALARY_STRUCTURE",
                    entity_name="HRSalaryStructure",
                    entity_id=struct.id
                )
                db.commit()
            except Exception:
                db.rollback()

            return self._to_dict(struct)


class HRStatutoryRuleServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRStatutoryRule, "HRStatutoryRule", "statutory_rule", "payroll")


class HRTaxSlabServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRTaxSlab, "HRTaxSlab", "tax_slab", "payroll")


class HRGarnishmentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRGarnishment, "HRGarnishment", "garnishment", "payroll")

    def list_by_employee(self, employee_id: UUID, organization_id: UUID) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(HRGarnishment).filter(
                HRGarnishment.employee_id == employee_id,
                HRGarnishment.organization_id == organization_id,
                HRGarnishment.is_deleted == False
            )
            q = apply_employee_security_filter(q, HRGarnishment)
            return [self._to_dict(x) for x in q.all()]


class HRCompensationRevisionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRCompensationRevision, "HRCompensationRevision", "compensation_revision", "payroll")

    def create_revision(self, organization_id: UUID, employee_id: UUID, old_structure_id: Optional[UUID], new_structure_id: UUID, effective_date: date, created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                revision = HRCompensationRevision(
                    organization_id=organization_id,
                    employee_id=employee_id,
                    effective_date=effective_date,
                    old_structure_id=old_structure_id,
                    new_structure_id=new_structure_id,
                    approval_status="Pending",
                    created_by=created_by,
                    updated_by=created_by
                )
                db.add(revision)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_COMPENSATION_REVISION",
                    entity_name="HRCompensationRevision",
                    entity_id=revision.id,
                    new_values={"employee_id": str(employee_id), "effective_date": str(effective_date)}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(revision)

    def approve_revision(self, revision_id: UUID, organization_id: UUID, approved_by: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            revision = db.query(HRCompensationRevision).filter(
                HRCompensationRevision.id == revision_id,
                HRCompensationRevision.organization_id == organization_id,
                HRCompensationRevision.is_deleted == False
            ).first()
            if not revision:
                return None

            if revision.approval_status != "Pending":
                raise ValueError("Revision is already processed")

            db.begin_nested()
            try:
                revision.approval_status = "Approved"
                revision.approved_by = approved_by
                revision.touch(updated_by=approved_by)
                
                # Make the new salary structure active as of the revision's effective date
                new_struct = db.query(HRSalaryStructure).filter(
                    HRSalaryStructure.id == revision.new_structure_id
                ).first()
                if new_struct:
                    new_struct.effective_date = revision.effective_date
                    new_struct.touch(updated_by=approved_by)

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=approved_by,
                    action="APPROVE_COMPENSATION_REVISION",
                    entity_name="HRCompensationRevision",
                    entity_id=revision.id,
                    new_values={"status": "Approved"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(revision)


class HRPayslipServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPayslip, "HRPayslip", "payslip", "payroll")

    def get_by_id_with_audit(self, payslip_id: UUID, organization_id: UUID, current_user_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(HRPayslip).filter(
                HRPayslip.id == payslip_id,
                HRPayslip.organization_id == organization_id,
                HRPayslip.is_deleted == False
            )
            q = apply_employee_security_filter(q, HRPayslip)
            payslip = q.first()
            if not payslip:
                return None

            db.begin_nested()
            try:
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=current_user_id,
                    action="VIEW_PAYSLIP",
                    entity_name="HRPayslip",
                    entity_id=payslip.id
                )
                db.commit()
            except Exception:
                db.rollback()

            return self._to_dict(payslip)

    def list_payslips(self, organization_id: UUID, payroll_run_id: Optional[UUID], employee_id: Optional[UUID], query: QueryParams) -> Dict[str, Any]:
        with SessionLocal() as db:
            q = db.query(HRPayslip).filter(
                HRPayslip.organization_id == organization_id,
                HRPayslip.is_deleted == False
            )
            if payroll_run_id:
                q = q.filter(HRPayslip.payroll_run_id == payroll_run_id)
            if employee_id:
                q = q.filter(HRPayslip.employee_id == employee_id)
                
            q = apply_employee_security_filter(q, HRPayslip)
            total = q.count()
            
            # Apply sorting
            if query.sort_by and hasattr(HRPayslip, query.sort_by):
                col = getattr(HRPayslip, query.sort_by)
                if query.sort_order.lower() == "desc":
                    q = q.order_by(col.desc())
                else:
                    q = q.order_by(col.asc())
            
            items = q.offset((query.page - 1) * query.limit).limit(query.limit).all()
            
            return {
                "items": [self._to_dict(item) for item in items],
                "total": total,
                "page": query.page,
                "limit": query.limit
            }


class HRPayrollRunServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPayrollRun, "HRPayrollRun", "payroll_run", "payroll")

    def create_run(self, organization_id: UUID, pay_period: str, triggered_by: UUID, reprocess: bool = False) -> Dict[str, Any]:
        from datetime import date
        import calendar
        import sqlalchemy as sa
        
        # Parse period (YYYY-MM)
        try:
            year, month = map(int, pay_period.split("-"))
            _, last_day = calendar.monthrange(year, month)
            period_start = date(year, month, 1)
            period_end = date(year, month, last_day)
        except Exception:
            raise ValueError("Invalid pay period format. Expected YYYY-MM.")

        with SessionLocal() as db:
            # Check for existing completed run
            existing_run = db.query(HRPayrollRun).filter(
                HRPayrollRun.organization_id == organization_id,
                HRPayrollRun.pay_period == pay_period,
                HRPayrollRun.run_status == "Completed",
                HRPayrollRun.is_deleted == False
            ).first()

            if existing_run:
                if not reprocess:
                    raise ValueError("A completed payroll run already exists for this period. Use reprocess=true to overwrite.")
                
                # Soft-delete previous run and its payslips
                db.begin_nested()
                try:
                    existing_run.is_deleted = True
                    existing_run.touch(updated_by=triggered_by)
                    db.query(HRPayslip).filter(
                        HRPayslip.payroll_run_id == existing_run.id
                    ).update({"is_deleted": True})
                    db.commit()
                except Exception as e:
                    db.rollback()
                    raise e

            db.begin_nested()
            try:
                # Create draft run record
                run = HRPayrollRun(
                    organization_id=organization_id,
                    pay_period=pay_period,
                    run_status="Processing",
                    run_date=date.today(),
                    triggered_by=triggered_by,
                    created_by=triggered_by,
                    updated_by=triggered_by
                )
                db.add(run)
                db.flush()

                # Get active, non-deleted employees in the organization
                from app.database.models.auth import Employee
                from app.database.models.compliance_pack import HRLegalEntity, HRCompliancePack, HRPackStatutoryRule
                employees = db.query(Employee).filter(
                    Employee.organization_id == organization_id,
                    Employee.is_deleted == False
                ).all()

                # Get default legal entity for the organization in case employee lacks one
                default_le = db.query(HRLegalEntity).filter(
                    HRLegalEntity.organization_id == organization_id,
                    HRLegalEntity.is_deleted == False
                ).first()

                for emp in employees:
                    emp_le_id = emp.legal_entity_id
                    if not emp_le_id and default_le:
                        emp_le_id = default_le.id

                    from app.services.jurisdiction_resolver import jurisdiction_resolver
                    resolved = jurisdiction_resolver.resolve_entity_jurisdiction(
                        db=db,
                        organization_id=organization_id,
                        legal_entity_id=emp_le_id,
                        work_location=emp.work_location,
                        as_of_date=period_end
                    )
                    pack_rules = resolved["rules"]

                    # Find active salary structure as of period_end
                    unapproved_ids = [r[0] for r in db.query(HRCompensationRevision.new_structure_id).filter(
                        HRCompensationRevision.approval_status != "Approved",
                        HRCompensationRevision.is_deleted == False
                    ).all() if r[0] is not None]
                    
                    q_struct = db.query(HRSalaryStructure).filter(
                        HRSalaryStructure.employee_id == emp.id,
                        HRSalaryStructure.organization_id == organization_id,
                        HRSalaryStructure.effective_date <= period_end,
                        HRSalaryStructure.is_deleted == False
                    )
                    if unapproved_ids:
                        q_struct = q_struct.filter(HRSalaryStructure.id.notin_(unapproved_ids))
                        
                    struct = q_struct.order_by(HRSalaryStructure.effective_date.desc()).first()

                    if not struct:
                        continue

                    # Base calculations
                    basic = struct.basic
                    hra = struct.hra
                    allowances = struct.allowances
                    bonus_val = struct.bonus
                    gross_pay = basic + hra + allowances + bonus_val
                    payslip_currency = struct.currency

                    # 0. 50%-basic-wage rule check
                    rule_50 = pack_rules.get("LabourCodes50Rule", {})
                    calc_basic = basic
                    calc_allowances = allowances
                    if rule_50.get("enabled", False):
                        ratio = Decimal(str(rule_50.get("ratio", 0.50)))
                        if allowances > gross_pay * ratio:
                            shortfall = (gross_pay * ratio) - basic
                            if shortfall > 0:
                                calc_basic = gross_pay * ratio
                                calc_allowances = allowances - shortfall

                    # 1. PF Deduction (India: basic * PF_rate)
                    pf_amount = Decimal("0.00")
                    employer_pf_amount = Decimal("0.00")
                    pf_rule = pack_rules.get("PF", {})
                    if pf_rule:
                        pf_rate = Decimal(str(pf_rule.get("rate", 0.12)))
                        emp_pf_rate = Decimal(str(pf_rule.get("employee_rate", pf_rate)))
                        employer_pf_rate = Decimal(str(pf_rule.get("employer_rate", pf_rate)))
                        
                        pf_amount = calc_basic * emp_pf_rate
                        employer_pf_amount = calc_basic * employer_pf_rate

                    # 2. ESI Deduction (India: gross_pay * ESI_rate if gross_pay <= 21,000)
                    esi_amount = Decimal("0.00")
                    employer_esi_amount = Decimal("0.00")
                    esi_rule = pack_rules.get("ESI", {})
                    if esi_rule:
                        esi_ceiling = Decimal(str(esi_rule.get("wage_ceiling", 21000.0)))
                        if gross_pay <= esi_ceiling:
                            esi_rate = Decimal(str(esi_rule.get("rate", 0.0075)))
                            employer_esi_rate = Decimal(str(esi_rule.get("employer_rate", 0.0325)))
                            esi_amount = gross_pay * esi_rate
                            employer_esi_amount = gross_pay * employer_esi_rate

                    # 3. Professional Tax (PT)
                    pt_amount = Decimal("0.00")
                    for slab in resolved["resolved_pt_slabs"]:
                        limit = Decimal(str(slab["limit"]))
                        if gross_pay <= limit:
                            pt_amount = Decimal(str(slab["amount"]))
                            break

                    # 4. TDS Deduction
                    tds_amount = Decimal("0.00")
                    tds_rule = pack_rules.get("TDS", {})
                    if tds_rule:
                        std_ded = Decimal(str(tds_rule.get("standard_deduction", 50000.0)))
                        annual_gross = gross_pay * Decimal("12.00")
                        taxable_income = max(Decimal("0.00"), annual_gross - std_ded)
                        annual_tax = Decimal("0.00")
                        for slab in tds_rule.get("slabs", []):
                            inc_from = Decimal(str(slab["income_from"]))
                            inc_to = Decimal(str(slab["income_to"])) if slab.get("income_to") is not None else None
                            if taxable_income > inc_from:
                                upper_limit = inc_to if inc_to is not None else taxable_income
                                taxable_in_slab = min(taxable_income, upper_limit) - inc_from
                                if taxable_in_slab > 0:
                                    annual_tax += taxable_in_slab * Decimal(str(slab["rate"]))
                            else:
                                break
                        tds_amount = annual_tax / Decimal("12.00")

                    # 5. Payment of Bonus Act
                    bonus_amount = Decimal("0.00")
                    bonus_rule = pack_rules.get("Bonus", {})
                    if bonus_rule:
                        ceiling = Decimal(str(bonus_rule.get("eligibility_ceiling", 21000.0)))
                        if gross_pay <= ceiling:
                            calc_ceiling = Decimal(str(bonus_rule.get("calculation_ceiling", 7000.0)))
                            bonus_basis = min(calc_basic, calc_ceiling)
                            bonus_rate = Decimal(str(bonus_rule.get("rate", 0.0833)))
                            bonus_amount = bonus_basis * bonus_rate

                    # 6. Payment of Gratuity Act
                    gratuity_provision = Decimal("0.00")
                    gratuity_rule = pack_rules.get("Gratuity", {})
                    if gratuity_rule:
                        gratuity_provision = (Decimal("15") / Decimal("26")) * (calc_basic / Decimal("12.00"))

                    # 7. Labour Welfare Fund (LWF)
                    lwf_amount = Decimal(str(resolved["resolved_lwf_amount"]))

                    # 8. Garnishments
                    garnishments_amount = Decimal("0.00")
                    garnishments = db.query(HRGarnishment).filter(
                        HRGarnishment.employee_id == emp.id,
                        HRGarnishment.organization_id == organization_id,
                        HRGarnishment.effective_from <= period_end,
                        sa.or_(HRGarnishment.effective_to == None, HRGarnishment.effective_to >= period_start),
                        HRGarnishment.is_active == True,
                        HRGarnishment.is_deleted == False
                    ).all()

                    for garn in garnishments:
                        if garn.is_percentage:
                            garnishments_amount += gross_pay * (garn.amount_or_percentage / Decimal("100.00"))
                        else:
                            garnishments_amount += garn.amount_or_percentage

                    # 9. Salary Advance Recovery
                    from app.database.models.scale_features import HRSalaryAdvanceRequest, HREmployeeLoan
                    advances = db.query(HRSalaryAdvanceRequest).filter(
                        HRSalaryAdvanceRequest.employee_id == emp.id,
                        HRSalaryAdvanceRequest.organization_id == organization_id,
                        HRSalaryAdvanceRequest.status == "Disbursed",
                        HRSalaryAdvanceRequest.is_deleted == False
                    ).all()
                    for adv in advances:
                        plan = adv.recovery_plan
                        total_cycles = plan.get("total_cycles", 1)
                        deducted_cycles = plan.get("deducted_cycles", 0)
                        amount_per_cycle = Decimal(str(plan.get("amount_per_cycle", 0.0)))
                        
                        if deducted_cycles < total_cycles:
                            garnishments_amount += amount_per_cycle
                            # Create a fresh new dict copy so SQLAlchemy detects the change
                            new_plan = dict(plan)
                            new_plan["deducted_cycles"] = deducted_cycles + 1
                            adv.recovery_plan = new_plan
                            if new_plan["deducted_cycles"] >= total_cycles:
                                adv.status = "Recovered"
                            db.add(adv)

                    # 10. Loan Recovery Repayment
                    loans = db.query(HREmployeeLoan).filter(
                        HREmployeeLoan.employee_id == emp.id,
                        HREmployeeLoan.organization_id == organization_id,
                        HREmployeeLoan.outstanding_balance > 0,
                        HREmployeeLoan.is_deleted == False
                    ).all()
                    for loan in loans:
                        schedule = loan.repayment_schedule
                        installment_amount = Decimal(str(schedule.get("installment_amount", 0.0)))
                        actual_deduct = min(loan.outstanding_balance, installment_amount)
                        garnishments_amount += actual_deduct
                        
                        # Update loan locally
                        loan.outstanding_balance -= actual_deduct
                        # Create a fresh new dict copy so SQLAlchemy detects the change
                        new_schedule = dict(schedule)
                        new_schedule["paid_installments"] = schedule.get("paid_installments", 0) + 1
                        loan.repayment_schedule = new_schedule
                        db.add(loan)

                    # Summarize
                    total_deductions = pf_amount + esi_amount + pt_amount + lwf_amount + tds_amount + garnishments_amount
                    net_pay = max(Decimal("0.00"), gross_pay - total_deductions)

                    payslip = HRPayslip(
                        organization_id=organization_id,
                        payroll_run_id=run.id,
                        employee_id=emp.id,
                        gross_pay=gross_pay,
                        total_deductions=total_deductions,
                        net_pay=net_pay,
                        basic=basic,
                        hra=hra,
                        allowances=allowances,
                        pf_amount=pf_amount,
                        employer_pf_amount=employer_pf_amount,
                        esi_amount=esi_amount,
                        employer_esi_amount=employer_esi_amount,
                        pt_amount=pt_amount,
                        lwf_amount=lwf_amount,
                        tds_amount=tds_amount,
                        garnishments_amount=garnishments_amount,
                        bonus_amount=bonus_amount + bonus_val,
                        gratuity_provision=gratuity_provision,
                        currency=payslip_currency,
                        created_by=triggered_by,
                        updated_by=triggered_by
                    )
                    db.add(payslip)

                # Set run to Completed
                run.run_status = "Completed"
                run.touch(updated_by=triggered_by)

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=triggered_by,
                    action="PROCESS_PAYROLL_RUN",
                    entity_name="HRPayrollRun",
                    entity_id=run.id,
                    new_values={"pay_period": pay_period, "status": "Completed"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            return self._to_dict(run)


hr_salary_structure_service = HRSalaryStructureServiceStub()
hr_statutory_rule_service = HRStatutoryRuleServiceStub()
hr_tax_slab_service = HRTaxSlabServiceStub()
hr_payroll_run_service = HRPayrollRunServiceStub()
hr_payslip_service = HRPayslipServiceStub()
hr_compensation_revision_service = HRCompensationRevisionServiceStub()
hr_garnishment_service = HRGarnishmentServiceStub()


class HRJobRequisitionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRJobRequisition, "HRJobRequisition", "recruiting", "recruiting")

    def approve(self, requisition_id: UUID, organization_id: UUID, actor_id: UUID, status: str) -> Dict[str, Any]:
        with SessionLocal() as db:
            req = db.query(HRJobRequisition).filter(
                HRJobRequisition.id == requisition_id,
                HRJobRequisition.organization_id == organization_id,
                HRJobRequisition.is_deleted == False
            ).first()
            if not req:
                raise ValueError("Requisition not found")
            if status not in ["Approved", "Rejected"]:
                raise ValueError("Invalid status")
            req.status = status
            req.touch(updated_by=actor_id)
            db.add(req)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="APPROVE_JOB_REQUISITION",
                entity_name="HRJobRequisition",
                entity_id=req.id,
                new_values={"status": status}
            )
            db.commit()
            return self._to_dict(req)

class HRJobPostingServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRJobPosting, "HRJobPosting", "recruiting", "recruiting")

class HRPipelineStageServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPipelineStage, "HRPipelineStage", "recruiting", "recruiting")

    def list(self, organization_id: UUID, query: QueryParams) -> Dict[str, Any]:
        with SessionLocal() as db:
            stages_count = db.query(HRPipelineStage).filter(
                HRPipelineStage.organization_id == organization_id,
                HRPipelineStage.is_deleted == False
            ).count()
            if stages_count == 0:
                db.begin_nested()
                try:
                    default_stages = ["Applied", "Screening", "Interview", "Offer", "Hired", "Rejected"]
                    for idx, stage_name in enumerate(default_stages, start=1):
                        stage = HRPipelineStage(
                            organization_id=organization_id,
                            stage_name=stage_name,
                            stage_order=idx
                        )
                        db.add(stage)
                    db.commit()
                except Exception:
                    db.rollback()
        return super().list(organization_id, query)

class HRCandidateServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRCandidate, "HRCandidate", "recruiting", "recruiting")

    def move_stage(self, candidate_id: UUID, organization_id: UUID, stage_id: UUID, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            cand = db.query(HRCandidate).filter(
                HRCandidate.id == candidate_id,
                HRCandidate.organization_id == organization_id,
                HRCandidate.is_deleted == False
            ).first()
            if not cand:
                raise ValueError("Candidate not found")
            
            stage = db.query(HRPipelineStage).filter(
                HRPipelineStage.id == stage_id,
                HRPipelineStage.organization_id == organization_id,
                HRPipelineStage.is_deleted == False
            ).first()
            if not stage:
                raise ValueError("Stage not found")
            
            cand.current_stage_id = stage_id
            cand.touch(updated_by=actor_id)
            db.add(cand)
            
            history = HRCandidateStageHistory(
                organization_id=organization_id,
                candidate_id=candidate_id,
                stage_id=stage_id,
                moved_by=actor_id
            )
            db.add(history)
            db.flush()
            
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="MOVE_CANDIDATE_STAGE",
                entity_name="HRCandidate",
                entity_id=cand.id,
                new_values={"stage_id": str(stage_id)}
            )
            db.commit()
            return self._to_dict(cand)

    def convert_to_employee(self, candidate_id: UUID, organization_id: UUID, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            cand = db.query(HRCandidate).filter(
                HRCandidate.id == candidate_id,
                HRCandidate.organization_id == organization_id,
                HRCandidate.is_deleted == False
            ).first()
            if not cand:
                raise ValueError("Candidate not found")
            
            offer = db.query(HROffer).filter(
                HROffer.candidate_id == candidate_id,
                HROffer.organization_id == organization_id,
                HROffer.is_deleted == False
            ).order_by(HROffer.created_at.desc()).first()
            
            if not offer or offer.status != "Accepted":
                raise ValueError("Cannot convert candidate: No accepted offer found")
            
            posting = cand.job_posting
            if not posting:
                raise ValueError("Candidate job posting context missing")
            
            from app.security.authentication.hash import hash_password
            default_password_hash = hash_password("password123")
            
            emp_role = db.query(Role).filter(
                Role.organization_id == organization_id,
                Role.name == "Employee",
                Role.is_deleted == False
            ).first()
            
            emp = Employee(
                organization_id=organization_id,
                first_name=cand.name.split()[0] if cand.name else "Firstname",
                last_name=cand.name.split()[1] if cand.name and len(cand.name.split()) > 1 else "Lastname",
                email=cand.email,
                password_hash=default_password_hash,
                department_id=posting.department_id,
                designation_id=posting.requisition.designation_id if posting.requisition is not None else None,
                is_active=True,
                work_location=cand.work_location,
                legal_entity_id=cand.legal_entity_id,
                country_code=cand.legal_entity.country_code if cand.legal_entity else None,
                job_grade_id=posting.job_grade_id or (posting.requisition.job_grade_id if posting.requisition is not None else None),
                job_family_id=posting.job_family_id or (posting.requisition.job_family_id if posting.requisition is not None else None)
            )
            db.add(emp)
            db.flush()
            
            if emp_role:
                from app.database.models.auth import employee_roles
                db.execute(employee_roles.insert().values(
                    employee_id=emp.id,
                    role_id=emp_role.id,
                    organization_id=organization_id
                ))
            
            hired_stage = db.query(HRPipelineStage).filter(
                HRPipelineStage.organization_id == organization_id,
                HRPipelineStage.stage_name == "Hired",
                HRPipelineStage.is_deleted == False
            ).first()
            if hired_stage:
                cand.current_stage_id = hired_stage.id
                cand.touch(updated_by=actor_id)
                db.add(cand)
                
                history = HRCandidateStageHistory(
                    organization_id=organization_id,
                    candidate_id=candidate_id,
                    stage_id=hired_stage.id,
                    moved_by=actor_id
                )
                db.add(history)
            
            db.flush()

            # Auto-create Onboarding Instance if a template exists
            from app.database.models.onboarding_offboarding import HROnboardingTemplate, HROnboardingInstance, HROnboardingInstanceTask
            tpl = db.query(HROnboardingTemplate).filter(
                HROnboardingTemplate.organization_id == organization_id,
                HROnboardingTemplate.applicable_department_id == emp.department_id,
                HROnboardingTemplate.applicable_designation_id == emp.designation_id,
                HROnboardingTemplate.is_deleted == False
            ).first()
            if not tpl and emp.department_id:
                tpl = db.query(HROnboardingTemplate).filter(
                    HROnboardingTemplate.organization_id == organization_id,
                    HROnboardingTemplate.applicable_department_id == emp.department_id,
                    HROnboardingTemplate.applicable_designation_id == None,
                    HROnboardingTemplate.is_deleted == False
                ).first()
            if not tpl and emp.designation_id:
                tpl = db.query(HROnboardingTemplate).filter(
                    HROnboardingTemplate.organization_id == organization_id,
                    HROnboardingTemplate.applicable_department_id == None,
                    HROnboardingTemplate.applicable_designation_id == emp.designation_id,
                    HROnboardingTemplate.is_deleted == False
                ).first()
            if not tpl:
                tpl = db.query(HROnboardingTemplate).filter(
                    HROnboardingTemplate.organization_id == organization_id,
                    HROnboardingTemplate.applicable_department_id == None,
                    HROnboardingTemplate.applicable_designation_id == None,
                    HROnboardingTemplate.is_deleted == False
                ).first()
                
            if tpl:
                onb = HROnboardingInstance(
                    organization_id=organization_id,
                    employee_id=emp.id,
                    template_id=tpl.id,
                    status="In Progress"
                )
                db.add(onb)
                db.flush()
                for task in tpl.tasks:
                    itask = HROnboardingInstanceTask(
                        organization_id=organization_id,
                        instance_id=onb.id,
                        task_name=task.task_name,
                        task_owner_role=task.task_owner_role,
                        task_order=task.task_order,
                        is_required=task.is_required,
                        status="Pending"
                    )
                    db.add(itask)
                db.flush()
            
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CONVERT_CANDIDATE_TO_EMPLOYEE",
                entity_name="HRCandidate",
                entity_id=cand.id,
                new_values={"employee_id": str(emp.id)}
            )
            db.commit()
            
            return {
                "id": str(emp.id),
                "first_name": emp.first_name,
                "last_name": emp.last_name,
                "email": emp.email,
                "department_id": str(emp.department_id),
                "designation_id": str(emp.designation_id) if emp.designation_id else None
            }

class HRInterviewServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRInterview, "HRInterview", "recruiting", "recruiting")

class HRInterviewScorecardServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRInterviewScorecard, "HRInterviewScorecard", "recruiting", "recruiting")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            interview_id = UUID(data["interview_id"]) if isinstance(data["interview_id"], str) else data["interview_id"]
            existing = db.query(HRInterviewScorecard).filter(
                HRInterviewScorecard.interview_id == interview_id,
                HRInterviewScorecard.interviewer_employee_id == created_by,
                HRInterviewScorecard.is_deleted == False
            ).first()
            if existing:
                raise DuplicateEntityException("You have already submitted a scorecard for this interview.")
        return super().create(organization_id, data, created_by)

class HROfferServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HROffer, "HROffer", "recruiting", "recruiting")

    def transition_status(self, offer_id: UUID, organization_id: UUID, actor_id: UUID, status: str) -> Dict[str, Any]:
        with SessionLocal() as db:
            offer = db.query(HROffer).filter(
                HROffer.id == offer_id,
                HROffer.organization_id == organization_id,
                HROffer.is_deleted == False
            ).first()
            if not offer:
                raise ValueError("Offer not found")
            
            valid_statuses = ["Draft", "Sent", "Accepted", "Declined", "Expired"]
            if status not in valid_statuses:
                raise ValueError(f"Invalid offer status: {status}")
            
            offer.status = status
            if status == "Sent":
                offer.sent_at = datetime.now(timezone.utc)
            elif status in ["Accepted", "Declined"]:
                offer.responded_at = datetime.now(timezone.utc)
                
            offer.touch(updated_by=actor_id)
            db.add(offer)
            db.flush()
            
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="TRANSITION_OFFER_STATUS",
                entity_name="HROffer",
                entity_id=offer.id,
                new_values={"status": status}
            )
            db.commit()
            return self._to_dict(offer)

hr_job_requisition_service = HRJobRequisitionServiceStub()
hr_job_posting_service = HRJobPostingServiceStub()
hr_pipeline_stage_service = HRPipelineStageServiceStub()
hr_candidate_service = HRCandidateServiceStub()
hr_interview_service = HRInterviewServiceStub()
hr_interview_scorecard_service = HRInterviewScorecardServiceStub()
hr_offer_service = HROfferServiceStub()


# ----------------- ONBOARDING & OFFBOARDING SERVICES -----------------

from app.database.models.onboarding_offboarding import (
    HROnboardingTemplate,
    HROnboardingTemplateTask,
    HROnboardingInstance,
    HROnboardingInstanceTask,
    HROffboardingTemplate,
    HROffboardingTemplateTask,
    HROffboardingInstance,
    HROffboardingInstanceTask,
    HRExitInterview,
)

class HROnboardingTemplateServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HROnboardingTemplate, "HROnboardingTemplate", "onboarding_offboarding", "onboarding_offboarding")

    def _to_dict(self, obj) -> Dict[str, Any]:
        res = super()._to_dict(obj)
        if isinstance(obj, HROnboardingTemplate):
            res["tasks"] = [
                {
                    "id": str(task.id),
                    "task_name": task.task_name,
                    "task_owner_role": task.task_owner_role,
                    "task_order": task.task_order,
                    "is_required": task.is_required
                } for task in obj.tasks if not task.is_deleted
            ]
        return res

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        tasks_data = data.pop("tasks", [])
        with SessionLocal() as db:
            tpl = HROnboardingTemplate(organization_id=organization_id, **data)
            db.add(tpl)
            db.flush()
            for idx, task in enumerate(tasks_data, start=1):
                t_task = HROnboardingTemplateTask(
                    organization_id=organization_id,
                    template_id=tpl.id,
                    task_name=task["task_name"],
                    task_owner_role=task["task_owner_role"],
                    task_order=task.get("task_order", idx),
                    is_required=task.get("is_required", True)
                )
                db.add(t_task)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_ONBOARDING_TEMPLATE",
                entity_name="HROnboardingTemplate",
                entity_id=tpl.id,
                new_values={"name": tpl.name}
            )
            db.commit()
            res = self.get_by_id(tpl.id, organization_id)
            if res is None:
                raise ValueError("Failed to retrieve created onboarding template.")
            return res


class HROffboardingTemplateServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HROffboardingTemplate, "HROffboardingTemplate", "onboarding_offboarding", "onboarding_offboarding")

    def _to_dict(self, obj) -> Dict[str, Any]:
        res = super()._to_dict(obj)
        if isinstance(obj, HROffboardingTemplate):
            res["tasks"] = [
                {
                    "id": str(task.id),
                    "task_name": task.task_name,
                    "task_owner_role": task.task_owner_role,
                    "task_order": task.task_order,
                    "is_required": task.is_required
                } for task in obj.tasks if not task.is_deleted
            ]
        return res

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        tasks_data = data.pop("tasks", [])
        with SessionLocal() as db:
            tpl = HROffboardingTemplate(organization_id=organization_id, **data)
            db.add(tpl)
            db.flush()
            for idx, task in enumerate(tasks_data, start=1):
                t_task = HROffboardingTemplateTask(
                    organization_id=organization_id,
                    template_id=tpl.id,
                    task_name=task["task_name"],
                    task_owner_role=task["task_owner_role"],
                    task_order=task.get("task_order", idx),
                    is_required=task.get("is_required", True)
                )
                db.add(t_task)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_OFFBOARDING_TEMPLATE",
                entity_name="HROffboardingTemplate",
                entity_id=tpl.id,
                new_values={"name": tpl.name}
            )
            db.commit()
            res = self.get_by_id(tpl.id, organization_id)
            if res is None:
                raise ValueError("Failed to retrieve created offboarding template.")
            return res


class HROnboardingInstanceServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HROnboardingInstance, "HROnboardingInstance", "onboarding_offboarding", "onboarding_offboarding")

    def _to_dict(self, obj) -> Dict[str, Any]:
        res = super()._to_dict(obj)
        if isinstance(obj, HROnboardingInstance):
            res["tasks"] = [
                {
                    "id": str(task.id),
                    "task_name": task.task_name,
                    "task_owner_role": task.task_owner_role,
                    "task_order": task.task_order,
                    "is_required": task.is_required,
                    "status": task.status,
                    "notes": task.notes,
                    "completed_at": task.completed_at.isoformat() if task.completed_at else None,
                    "completed_by": str(task.completed_by) if task.completed_by else None
                } for task in obj.tasks if not task.is_deleted
            ]
        return res

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        employee_id_str = data.get("employee_id")
        if not employee_id_str:
            raise ValueError("employee_id is required")
        emp_id = UUID(employee_id_str) if isinstance(employee_id_str, str) else employee_id_str
        
        with SessionLocal() as db:
            emp = db.query(Employee).filter(Employee.id == emp_id, Employee.is_deleted == False).first()
            if not emp:
                raise ValueError("Employee not found")

            # Resolve template
            tpl = db.query(HROnboardingTemplate).filter(
                HROnboardingTemplate.organization_id == organization_id,
                HROnboardingTemplate.applicable_department_id == emp.department_id,
                HROnboardingTemplate.applicable_designation_id == emp.designation_id,
                HROnboardingTemplate.is_deleted == False
            ).first()
            if not tpl and emp.department_id:
                tpl = db.query(HROnboardingTemplate).filter(
                    HROnboardingTemplate.organization_id == organization_id,
                    HROnboardingTemplate.applicable_department_id == emp.department_id,
                    HROnboardingTemplate.applicable_designation_id == None,
                    HROnboardingTemplate.is_deleted == False
                ).first()
            if not tpl and emp.designation_id:
                tpl = db.query(HROnboardingTemplate).filter(
                    HROnboardingTemplate.organization_id == organization_id,
                    HROnboardingTemplate.applicable_department_id == None,
                    HROnboardingTemplate.applicable_designation_id == emp.designation_id,
                    HROnboardingTemplate.is_deleted == False
                ).first()
            if not tpl:
                tpl = db.query(HROnboardingTemplate).filter(
                    HROnboardingTemplate.organization_id == organization_id,
                    HROnboardingTemplate.applicable_department_id == None,
                    HROnboardingTemplate.applicable_designation_id == None,
                    HROnboardingTemplate.is_deleted == False
                ).first()

            if not tpl:
                raise ValueError("No matching onboarding template found for employee's department/designation, and no default template exists")

            instance = HROnboardingInstance(
                organization_id=organization_id,
                employee_id=emp_id,
                template_id=tpl.id,
                status="In Progress",
                buddy_employee_id=data.get("buddy_employee_id")
            )
            db.add(instance)
            db.flush()

            for task in tpl.tasks:
                itask = HROnboardingInstanceTask(
                    organization_id=organization_id,
                    instance_id=instance.id,
                    task_name=task.task_name,
                    task_owner_role=task.task_owner_role,
                    task_order=task.task_order,
                    is_required=task.is_required,
                    status="Pending"
                )
                db.add(itask)

            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_ONBOARDING_INSTANCE",
                entity_name="HROnboardingInstance",
                entity_id=instance.id,
                new_values={"employee_id": str(emp_id)}
            )
            db.commit()
            res = self.get_by_id(instance.id, organization_id)
            if res is None:
                raise ValueError("Failed to retrieve created onboarding instance.")
            return res

    def assign_buddy(self, instance_id: UUID, organization_id: UUID, buddy_employee_id: UUID, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            instance = db.query(HROnboardingInstance).filter(
                HROnboardingInstance.id == instance_id,
                HROnboardingInstance.organization_id == organization_id,
                HROnboardingInstance.is_deleted == False
            ).first()
            if not instance:
                raise ValueError("Onboarding instance not found")
            
            instance.buddy_employee_id = buddy_employee_id
            instance.touch(updated_by=actor_id)
            db.add(instance)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="ASSIGN_ONBOARDING_BUDDY",
                entity_name="HROnboardingInstance",
                entity_id=instance_id,
                new_values={"buddy_employee_id": str(buddy_employee_id)}
            )
            db.commit()
            return self._to_dict(instance)

    def update_task(self, instance_id: UUID, task_id: UUID, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        status_val = data.get("status")
        notes = data.get("notes")
        with SessionLocal() as db:
            task = db.query(HROnboardingInstanceTask).filter(
                HROnboardingInstanceTask.id == task_id,
                HROnboardingInstanceTask.instance_id == instance_id,
                HROnboardingInstanceTask.organization_id == organization_id,
                HROnboardingInstanceTask.is_deleted == False
            ).first()
            if not task:
                raise ValueError("Onboarding task not found")

            if status_val:
                valid_statuses = ["Pending", "In Progress", "Complete", "Skipped"]
                if status_val not in valid_statuses:
                    raise ValueError(f"Invalid task status: {status_val}")
                task.status = status_val
                if status_val in ["Complete", "Skipped"]:
                    task.completed_at = datetime.now(timezone.utc)
                    task.completed_by = actor_id

            if notes is not None:
                task.notes = notes

            task.touch(updated_by=actor_id)
            db.add(task)
            db.flush()

            # Check if all required tasks for this instance are Complete/Skipped
            all_tasks = db.query(HROnboardingInstanceTask).filter(
                HROnboardingInstanceTask.instance_id == instance_id,
                HROnboardingInstanceTask.is_deleted == False
            ).all()
            
            required_done = True
            for t in all_tasks:
                if t.is_required and t.status not in ["Complete", "Skipped"]:
                    required_done = False
                    break
            
            if required_done:
                inst = db.query(HROnboardingInstance).filter(HROnboardingInstance.id == instance_id).first()
                if inst and inst.status != "Completed":
                    inst.status = "Completed"
                    inst.touch(updated_by=actor_id)
                    db.add(inst)
                    create_audit_entry(
                        db=db,
                        organization_id=organization_id,
                        actor_id=actor_id,
                        action="COMPLETE_ONBOARDING_INSTANCE",
                        entity_name="HROnboardingInstance",
                        entity_id=instance_id,
                        new_values={"status": "Completed"}
                    )

            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="UPDATE_ONBOARDING_TASK",
                entity_name="HROnboardingInstanceTask",
                entity_id=task_id,
                new_values={"status": status_val}
            )
            db.commit()
            return self._to_dict(task)


class HROffboardingInstanceServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HROffboardingInstance, "HROffboardingInstance", "onboarding_offboarding", "onboarding_offboarding")

    def _to_dict(self, obj) -> Dict[str, Any]:
        res = super()._to_dict(obj)
        if isinstance(obj, HROffboardingInstance):
            res["tasks"] = [
                {
                    "id": str(task.id),
                    "task_name": task.task_name,
                    "task_owner_role": task.task_owner_role,
                    "task_order": task.task_order,
                    "is_required": task.is_required,
                    "status": task.status,
                    "notes": task.notes,
                    "completed_at": task.completed_at.isoformat() if task.completed_at else None,
                    "completed_by": str(task.completed_by) if task.completed_by else None
                } for task in obj.tasks if not task.is_deleted
            ]
        return res

    def initiate_offboarding(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        employee_id_str = data.get("employee_id")
        if not employee_id_str:
            raise ValueError("employee_id is required")
        emp_id = UUID(employee_id_str) if isinstance(employee_id_str, str) else employee_id_str
        last_working_day = date.fromisoformat(data["last_working_day"]) if isinstance(data["last_working_day"], str) else data["last_working_day"]
        reason = data["reason"]
        
        with SessionLocal() as db:
            emp = db.query(Employee).filter(Employee.id == emp_id, Employee.is_deleted == False).first()
            if not emp:
                raise ValueError("Employee not found")

            # Resolve template
            tpl = db.query(HROffboardingTemplate).filter(
                HROffboardingTemplate.organization_id == organization_id,
                HROffboardingTemplate.applicable_department_id == emp.department_id,
                HROffboardingTemplate.applicable_designation_id == emp.designation_id,
                HROffboardingTemplate.is_deleted == False
            ).first()
            if not tpl and emp.department_id:
                tpl = db.query(HROffboardingTemplate).filter(
                    HROffboardingTemplate.organization_id == organization_id,
                    HROffboardingTemplate.applicable_department_id == emp.department_id,
                    HROffboardingTemplate.applicable_designation_id == None,
                    HROffboardingTemplate.is_deleted == False
                ).first()
            if not tpl and emp.designation_id:
                tpl = db.query(HROffboardingTemplate).filter(
                    HROffboardingTemplate.organization_id == organization_id,
                    HROffboardingTemplate.applicable_department_id == None,
                    HROffboardingTemplate.applicable_designation_id == emp.designation_id,
                    HROffboardingTemplate.is_deleted == False
                ).first()
            if not tpl:
                tpl = db.query(HROffboardingTemplate).filter(
                    HROffboardingTemplate.organization_id == organization_id,
                    HROffboardingTemplate.applicable_department_id == None,
                    HROffboardingTemplate.applicable_designation_id == None,
                    HROffboardingTemplate.is_deleted == False
                ).first()

            if not tpl:
                raise ValueError("No matching offboarding template found for employee's department/designation, and no default template exists")

            # Update Employee status to "Notice Period"
            emp.employment_status = "Notice Period"
            emp.touch(updated_by=actor_id)
            db.add(emp)

            instance = HROffboardingInstance(
                organization_id=organization_id,
                employee_id=emp_id,
                template_id=tpl.id,
                status="In Progress",
                last_working_day=last_working_day,
                reason=reason
            )
            db.add(instance)
            db.flush()

            for task in tpl.tasks:
                itask = HROffboardingInstanceTask(
                    organization_id=organization_id,
                    instance_id=instance.id,
                    task_name=task.task_name,
                    task_owner_role=task.task_owner_role,
                    task_order=task.task_order,
                    is_required=task.is_required,
                    status="Pending"
                )
                db.add(itask)

            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="INITIATE_OFFBOARDING_INSTANCE",
                entity_name="HROffboardingInstance",
                entity_id=instance.id,
                new_values={"employee_id": str(emp_id), "employment_status": "Notice Period"}
            )
            db.commit()
            res = self.get_by_id(instance.id, organization_id)
            if res is None:
                raise ValueError("Failed to retrieve initiated offboarding instance.")
            return res

    def update_task(self, instance_id: UUID, task_id: UUID, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        status_val = data.get("status")
        notes = data.get("notes")
        with SessionLocal() as db:
            task = db.query(HROffboardingInstanceTask).filter(
                HROffboardingInstanceTask.id == task_id,
                HROffboardingInstanceTask.instance_id == instance_id,
                HROffboardingInstanceTask.organization_id == organization_id,
                HROffboardingInstanceTask.is_deleted == False
            ).first()
            if not task:
                raise ValueError("Offboarding task not found")

            if status_val:
                valid_statuses = ["Pending", "In Progress", "Complete", "Skipped"]
                if status_val not in valid_statuses:
                    raise ValueError(f"Invalid task status: {status_val}")
                task.status = status_val
                if status_val in ["Complete", "Skipped"]:
                    task.completed_at = datetime.now(timezone.utc)
                    task.completed_by = actor_id

            if notes is not None:
                task.notes = notes

            task.touch(updated_by=actor_id)
            db.add(task)
            db.flush()

            # Check if all required tasks for this instance are Complete/Skipped
            all_tasks = db.query(HROffboardingInstanceTask).filter(
                HROffboardingInstanceTask.instance_id == instance_id,
                HROffboardingInstanceTask.is_deleted == False
            ).all()
            
            required_done = True
            for t in all_tasks:
                if t.is_required and t.status not in ["Complete", "Skipped"]:
                    required_done = False
                    break
            
            if required_done:
                inst = db.query(HROffboardingInstance).filter(HROffboardingInstance.id == instance_id).first()
                if inst and inst.status != "Completed":
                    inst.status = "Completed"
                    inst.touch(updated_by=actor_id)
                    db.add(inst)
                    
                    # Update employee's status to "Offboarded"
                    emp = db.query(Employee).filter(Employee.id == inst.employee_id).first()
                    gratuity_payout_str = "0.00"
                    if emp:
                        emp.employment_status = "Offboarded"
                        emp.is_active = False
                        db.add(emp)
                        
                        # Calculate Gratuity Payout if employee has an active salary structure
                        struct = db.query(HRSalaryStructure).filter(
                            HRSalaryStructure.employee_id == emp.id,
                            HRSalaryStructure.organization_id == organization_id,
                            HRSalaryStructure.is_deleted == False
                        ).order_by(HRSalaryStructure.effective_date.desc()).first()
                        if struct:
                            tenure_days = (date.today() - emp.created_at.date()).days
                            tenure_years = Decimal(str(tenure_days)) / Decimal("365.25")
                            if tenure_years >= Decimal("5.0"):
                                gratuity_payout = (Decimal("15") / Decimal("26")) * struct.basic * tenure_years
                                gratuity_payout_str = str(gratuity_payout.quantize(Decimal("1.00")))

                        # Create Alumni Record
                        from app.database.models.scale_features import HRAlumniRecord
                        alumni = HRAlumniRecord(
                            organization_id=organization_id,
                            former_employee_reference=emp.id,
                            last_role=emp.designation.name if emp.designation else "Employee",
                            last_department=emp.department.name if emp.department else "Department",
                            departure_date=date.today(),
                            rehire_eligible=True,
                            alumni_network_opt_in=True
                        )
                        db.add(alumni)

                    create_audit_entry(
                        db=db,
                        organization_id=organization_id,
                        actor_id=actor_id,
                        action="COMPLETE_OFFBOARDING_INSTANCE",
                        entity_name="HROffboardingInstance",
                        entity_id=instance_id,
                        new_values={
                            "status": "Completed", 
                            "employment_status": "Offboarded",
                            "gratuity_payout": gratuity_payout_str
                        }
                    )

            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="UPDATE_OFFBOARDING_TASK",
                entity_name="HROffboardingInstanceTask",
                entity_id=task_id,
                new_values={"status": status_val}
            )
            db.commit()
            return self._to_dict(task)


class HRExitInterviewServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRExitInterview, "HRExitInterview", "onboarding_offboarding", "onboarding_offboarding")

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            # Enforce that offboarding instance exists
            instance_id = UUID(data["offboarding_instance_id"]) if isinstance(data["offboarding_instance_id"], str) else data["offboarding_instance_id"]
            inst = db.query(HROffboardingInstance).filter(
                HROffboardingInstance.id == instance_id,
                HROffboardingInstance.organization_id == organization_id,
                HROffboardingInstance.is_deleted == False
            ).first()
            if not inst:
                raise ValueError("Offboarding instance not found")

            # Check duplicate exit interview
            existing = db.query(HRExitInterview).filter(
                HRExitInterview.offboarding_instance_id == instance_id,
                HRExitInterview.is_deleted == False
            ).first()
            if existing:
                raise ValueError("Exit interview already conducted for this offboarding instance")

            interview = HRExitInterview(
                organization_id=organization_id,
                offboarding_instance_id=instance_id,
                conducted_by_employee_id=actor_id,
                structured_responses=data["structured_responses"],
                overall_sentiment=data.get("overall_sentiment")
            )
            db.add(interview)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CONDUCT_EXIT_INTERVIEW",
                entity_name="HRExitInterview",
                entity_id=interview.id,
                new_values={"offboarding_instance_id": str(instance_id)}
            )
            db.commit()
            return self._to_dict(interview)


hr_onboarding_template_service = HROnboardingTemplateServiceStub()
hr_offboarding_template_service = HROffboardingTemplateServiceStub()
hr_onboarding_instance_service = HROnboardingInstanceServiceStub()
hr_offboarding_instance_service = HROffboardingInstanceServiceStub()
hr_exit_interview_service = HRExitInterviewServiceStub()


class HRReviewCycleServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRReviewCycle, "HRReviewCycle", "performance", "performance")

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            p_start = date.fromisoformat(data["period_start"]) if isinstance(data["period_start"], str) else data["period_start"]
            p_end = date.fromisoformat(data["period_end"]) if isinstance(data["period_end"], str) else data["period_end"]
            
            cycle = HRReviewCycle(
                organization_id=organization_id,
                name=data["name"],
                period_start=p_start,
                period_end=p_end,
                status=data.get("status", "Planned"),
                triggered_by=data.get("triggered_by", "manual")
            )
            db.add(cycle)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_REVIEW_CYCLE",
                entity_name="HRReviewCycle",
                entity_id=cycle.id,
                new_values={"name": cycle.name}
            )
            db.commit()
            return self._to_dict(cycle)


class HRGoalServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRGoal, "HRGoal", "performance", "performance")

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            cycle_id = data.get("review_cycle_id")
            if cycle_id:
                cycle_id = UUID(cycle_id) if isinstance(cycle_id, str) else cycle_id
            
            parent_id = data.get("parent_goal_id")
            if parent_id:
                parent_id = UUID(parent_id) if isinstance(parent_id, str) else parent_id
            
            weight_val = data.get("weight", Decimal("0.00"))
            weight = Decimal(str(weight_val)) if weight_val is not None else Decimal("0.00")
            
            goal = HRGoal(
                organization_id=organization_id,
                employee_id=UUID(data["employee_id"]) if isinstance(data["employee_id"], str) else data["employee_id"],
                review_cycle_id=cycle_id,
                parent_goal_id=parent_id,
                description=data["description"],
                target_metric=data["target_metric"],
                weight=weight,
                status=data.get("status", "Draft")
            )
            db.add(goal)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_GOAL",
                entity_name="HRGoal",
                entity_id=goal.id,
                new_values={"description": goal.description}
            )
            db.commit()
            return self._to_dict(goal)


class HRFeedbackEntryServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRFeedbackEntry, "HRFeedbackEntry", "performance", "performance")

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            feedback = HRFeedbackEntry(
                organization_id=organization_id,
                employee_id=UUID(data["employee_id"]) if isinstance(data["employee_id"], str) else data["employee_id"],
                author_employee_id=actor_id,
                entry_type=data.get("entry_type", "Peer"),
                content=data["content"],
                visibility_scope=data.get("visibility_scope", "Subject+Manager")
            )
            db.add(feedback)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_FEEDBACK_ENTRY",
                entity_name="HRFeedbackEntry",
                entity_id=feedback.id,
                new_values={"employee_id": str(feedback.employee_id)}
            )
            db.commit()
            return self._to_dict(feedback)


class HRReviewInstanceServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRReviewInstance, "HRReviewInstance", "performance", "performance")

    def _to_dict(self, obj) -> Dict[str, Any]:
        res = super()._to_dict(obj)
        if isinstance(obj, HRReviewInstance):
            from app.security.context import current_user_ctx
            current_user = current_user_ctx.get()
            
            # Filter responses
            allowed_responses = []
            for resp in obj.responses:
                if not resp.is_deleted:
                    # If not finalized, standard reviewers can only see their own responses
                    if obj.status != "Finalized" and current_user:
                        is_admin = any(role.name == "Administrator" for role in current_user.roles)
                        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
                        if not is_admin and not is_recruiter and resp.reviewer_employee_id != current_user.id:
                            continue
                    
                    allowed_responses.append({
                        "id": str(resp.id),
                        "reviewer_employee_id": str(resp.reviewer_employee_id),
                        "reviewer_type": resp.reviewer_type,
                        "ratings": resp.ratings,
                        "comments": resp.comments,
                        "submitted_at": resp.submitted_at.isoformat() if resp.submitted_at else None
                    })
            res["responses"] = allowed_responses
        return res

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            inst = HRReviewInstance(
                organization_id=organization_id,
                review_cycle_id=UUID(data["review_cycle_id"]) if isinstance(data["review_cycle_id"], str) else data["review_cycle_id"],
                employee_id=UUID(data["employee_id"]) if isinstance(data["employee_id"], str) else data["employee_id"],
                status=data.get("status", "Pending"),
                final_rating=Decimal(str(data["final_rating"])) if data.get("final_rating") is not None else None
            )
            db.add(inst)
            db.flush()
            
            # Sync draft legacy performance record
            legacy_perf = Performance(
                organization_id=organization_id,
                employee_id=inst.employee_id,
                reviewer_id=actor_id,
                review_date=date.today(),
                score=Decimal("0.00"),
                comments="Draft review initialized via review cycle.",
                status="Draft",
                review_instance_id=inst.id
            )
            db.add(legacy_perf)
            db.flush()
            
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_REVIEW_INSTANCE",
                entity_name="HRReviewInstance",
                entity_id=inst.id,
                new_values={"employee_id": str(inst.employee_id)}
            )
            db.commit()
            return self._to_dict(inst)

    def finalize(self, instance_id: UUID, organization_id: UUID, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            inst = db.query(HRReviewInstance).filter(
                HRReviewInstance.id == instance_id,
                HRReviewInstance.organization_id == organization_id,
                HRReviewInstance.is_deleted == False
            ).first()
            if not inst:
                raise ValueError("Review instance not found")
            if inst.status == "Finalized":
                return self._to_dict(inst)

            # Compute average rating from submitted responses
            scores = []
            comments_list = []
            print(f"Finalizing review. responses count in DB relationship: {len(inst.responses)}")
            for resp in inst.responses:
                print(f"Response: is_deleted={resp.is_deleted}, ratings={resp.ratings}, type={resp.reviewer_type}")
                if not resp.is_deleted:
                    if resp.ratings:
                        vals = [float(v) for v in resp.ratings.values() if isinstance(v, (int, float, Decimal))]
                        print(f"Vals extracted from ratings: {vals}")
                        if vals:
                            scores.append(sum(vals) / len(vals))
                    if resp.comments:
                        comments_list.append(f"[{resp.reviewer_type}] {resp.comments}")

            avg_score = sum(scores) / len(scores) if scores else 0.00
            final_rating = Decimal(f"{avg_score:.2f}")
            print(f"Computed final rating: {final_rating} from scores {scores}")

            inst.status = "Finalized"
            inst.final_rating = final_rating
            inst.touch(updated_by=actor_id)
            
            # Sync to legacy Performance review
            legacy = db.query(Performance).filter(
                Performance.review_instance_id == inst.id,
                Performance.organization_id == organization_id,
                Performance.is_deleted == False
            ).first()
            
            if not legacy:
                legacy = Performance(
                    organization_id=organization_id,
                    employee_id=inst.employee_id,
                    reviewer_id=actor_id,
                    review_date=date.today(),
                    score=final_rating,
                    comments="; ".join(comments_list) or "Finalized review from 360 feedback.",
                    status="Completed",
                    review_instance_id=inst.id
                )
                db.add(legacy)
            else:
                legacy.score = final_rating
                legacy.comments = "; ".join(comments_list) or legacy.comments
                legacy.status = "Completed"
                legacy.review_instance_id = inst.id
                legacy.touch(updated_by=actor_id)
                db.add(legacy)
            
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="FINALIZE_REVIEW_INSTANCE",
                entity_name="HRReviewInstance",
                entity_id=inst.id,
                new_values={"final_rating": str(final_rating)}
            )
            db.commit()
            return self._to_dict(inst)


class HRReviewResponseServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRReviewResponse, "HRReviewResponse", "performance", "performance")

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            instance_id = UUID(data["review_instance_id"]) if isinstance(data["review_instance_id"], str) else data["review_instance_id"]
            
            inst = db.query(HRReviewInstance).filter(
                HRReviewInstance.id == instance_id,
                HRReviewInstance.organization_id == organization_id,
                HRReviewInstance.is_deleted == False
            ).first()
            if not inst:
                raise ValueError("Review instance not found")
            if inst.status == "Finalized":
                raise ValueError("Cannot submit review response for finalized cycle")

            # Check duplicate submissions
            existing = db.query(HRReviewResponse).filter(
                HRReviewResponse.review_instance_id == instance_id,
                HRReviewResponse.reviewer_employee_id == actor_id,
                HRReviewResponse.is_deleted == False
            ).first()
            if existing:
                raise ValueError("You have already submitted a review response for this instance")

            resp = HRReviewResponse(
                organization_id=organization_id,
                review_instance_id=instance_id,
                reviewer_employee_id=actor_id,
                reviewer_type=data.get("reviewer_type", "Self"),
                ratings=data["ratings"],
                comments=data.get("comments")
            )
            db.add(resp)
            db.flush()
            
            if inst.status == "Pending":
                inst.status = "In Progress"
                db.add(inst)

            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="SUBMIT_REVIEW_RESPONSE",
                entity_name="HRReviewResponse",
                entity_id=resp.id,
                new_values={"reviewer_type": resp.reviewer_type}
            )
            db.commit()
            return self._to_dict(resp)


class HRCalibrationAdjustmentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRCalibrationAdjustment, "HRCalibrationAdjustment", "performance", "performance")

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            instance_id = UUID(data["review_instance_id"]) if isinstance(data["review_instance_id"], str) else data["review_instance_id"]
            inst = db.query(HRReviewInstance).filter(
                HRReviewInstance.id == instance_id,
                HRReviewInstance.organization_id == organization_id,
                HRReviewInstance.is_deleted == False
            ).first()
            if not inst:
                raise ValueError("Review instance not found")

            pre_val = inst.final_rating or Decimal("0.00")
            post_val = Decimal(str(data["post_calibration_rating"]))
            
            adj = HRCalibrationAdjustment(
                organization_id=organization_id,
                review_instance_id=instance_id,
                pre_calibration_rating=pre_val,
                post_calibration_rating=post_val,
                adjusted_by=actor_id,
                justification=data["justification"]
            )
            db.add(adj)
            db.flush()
            
            inst.status = "Calibrated"
            inst.final_rating = post_val
            inst.touch(updated_by=actor_id)
            
            # Sync to legacy Performance record
            legacy = db.query(Performance).filter(
                Performance.review_instance_id == inst.id,
                Performance.organization_id == organization_id,
                Performance.is_deleted == False
            ).first()
            if legacy:
                legacy.score = post_val
                legacy.touch(updated_by=actor_id)
                db.add(legacy)

            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CALIBRATE_REVIEW_RATING",
                entity_name="HRCalibrationAdjustment",
                entity_id=adj.id,
                new_values={"post_calibration_rating": str(post_val)}
            )
            db.commit()
            return self._to_dict(adj)


class HRPIPServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPIP, "HRPIP", "performance", "performance")

    def _to_dict(self, obj) -> Dict[str, Any]:
        res = super()._to_dict(obj)
        if isinstance(obj, HRPIP):
            res["checkins"] = [
                {
                    "id": str(c.id),
                    "checkin_date": c.checkin_date.isoformat(),
                    "notes": c.notes,
                    "conducted_by": str(c.conducted_by)
                } for c in obj.checkins if not c.is_deleted
            ]
        return res

    def create(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            s_date = date.fromisoformat(data["start_date"]) if isinstance(data["start_date"], str) else data["start_date"]
            e_date = date.fromisoformat(data["target_end_date"]) if isinstance(data["target_end_date"], str) else data["target_end_date"]
            
            pip = HRPIP(
                organization_id=organization_id,
                employee_id=UUID(data["employee_id"]) if isinstance(data["employee_id"], str) else data["employee_id"],
                reason=data["reason"],
                goals_to_address=data["goals_to_address"],
                start_date=s_date,
                target_end_date=e_date,
                check_in_frequency=data["check_in_frequency"],
                outcome=data.get("outcome"),
                created_by=actor_id
            )
            db.add(pip)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_PIP",
                entity_name="HRPIP",
                entity_id=pip.id,
                new_values={"employee_id": str(pip.employee_id)}
            )
            db.commit()
            return self._to_dict(pip)

    def add_checkin(self, pip_id: UUID, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            pip = db.query(HRPIP).filter(
                HRPIP.id == pip_id,
                HRPIP.organization_id == organization_id,
                HRPIP.is_deleted == False
            ).first()
            if not pip:
                raise ValueError("PIP not found")
                
            c_date = date.fromisoformat(data["checkin_date"]) if isinstance(data["checkin_date"], str) else data["checkin_date"]
            checkin = HRPIPCheckin(
                organization_id=organization_id,
                pip_id=pip_id,
                checkin_date=c_date,
                notes=data["notes"],
                conducted_by=actor_id
            )
            db.add(checkin)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CREATE_PIP_CHECKIN",
                entity_name="HRPIPCheckin",
                entity_id=checkin.id,
                new_values={"pip_id": str(pip_id)}
            )
            db.commit()
            return self._to_dict(pip)

    def close_pip(self, pip_id: UUID, organization_id: UUID, outcome: str, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            pip = db.query(HRPIP).filter(
                HRPIP.id == pip_id,
                HRPIP.organization_id == organization_id,
                HRPIP.is_deleted == False
            ).first()
            if not pip:
                raise ValueError("PIP not found")
            pip.outcome = outcome
            pip.touch(updated_by=actor_id)
            db.add(pip)
            db.flush()
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CLOSE_PIP",
                entity_name="HRPIP",
                entity_id=pip.id,
                new_values={"outcome": outcome}
            )
            db.commit()
            return self._to_dict(pip)


hr_review_cycle_service = HRReviewCycleServiceStub()
hr_goal_service = HRGoalServiceStub()
hr_feedback_entry_service = HRFeedbackEntryServiceStub()
hr_review_instance_service = HRReviewInstanceServiceStub()
hr_review_response_service = HRReviewResponseServiceStub()
hr_calibration_adjustment_service = HRCalibrationAdjustmentServiceStub()
hr_pip_service = HRPIPServiceStub()


class HRSafetyIncidentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRSafetyIncident, "HRSafetyIncident", "health_safety", "health_safety")


class HROccupationalHealthCaseServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HROccupationalHealthCase, "HROccupationalHealthCase", "health_safety", "health_safety")

    def transition_status(self, case_id: UUID, organization_id: UUID, status: str, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            case = db.query(HROccupationalHealthCase).filter(
                HROccupationalHealthCase.id == case_id,
                HROccupationalHealthCase.organization_id == organization_id,
                HROccupationalHealthCase.is_deleted == False
            ).first()
            if not case:
                raise ValueError("Occupational health case not found")
                
            old_status = case.case_status
            case.case_status = status
            if status == "Closed":
                case.closed_at = datetime.now(timezone.utc)
            case.touch(updated_by=actor_id)
            db.add(case)
            db.flush()
            
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="TRANSITION_CASE_STATUS",
                entity_name="HROccupationalHealthCase",
                entity_id=case.id,
                old_values={"case_status": old_status},
                new_values={"case_status": status}
            )
            db.commit()
            return self._to_dict(case)


class HRRehabCaseServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRRehabCase, "HRRehabCase", "health_safety", "health_safety")

    def transition_status(self, case_id: UUID, organization_id: UUID, status: str, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            case = db.query(HRRehabCase).filter(
                HRRehabCase.id == case_id,
                HRRehabCase.organization_id == organization_id,
                HRRehabCase.is_deleted == False
            ).first()
            if not case:
                raise ValueError("Rehab case not found")
                
            old_status = case.status
            case.status = status
            case.touch(updated_by=actor_id)
            db.add(case)
            db.flush()
            
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="TRANSITION_REHAB_CASE_STATUS",
                entity_name="HRRehabCase",
                entity_id=case.id,
                old_values={"status": old_status},
                new_values={"status": status}
            )
            db.commit()
            return self._to_dict(case)


class HRReturnToWorkPlanServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRReturnToWorkPlan, "HRReturnToWorkPlan", "health_safety", "health_safety")

    def progress_stage(self, plan_id: UUID, organization_id: UUID, next_stage: int, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            plan = db.query(HRReturnToWorkPlan).filter(
                HRReturnToWorkPlan.id == plan_id,
                HRReturnToWorkPlan.organization_id == organization_id,
                HRReturnToWorkPlan.is_deleted == False
            ).first()
            if not plan:
                raise ValueError("Return to work plan not found")
            
            old_stage = plan.current_stage
            plan.current_stage = next_stage
            plan.touch(updated_by=actor_id)
            db.add(plan)
            db.flush()
            
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="PROGRESS_RTW_PLAN_STAGE",
                entity_name="HRReturnToWorkPlan",
                entity_id=plan.id,
                old_values={"current_stage": old_stage},
                new_values={"current_stage": next_stage}
            )
            db.commit()
            return self._to_dict(plan)


class HRAccommodationRequestServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRAccommodationRequest, "HRAccommodationRequest", "health_safety", "health_safety")


class HRFitnessForDutyCertificationServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRFitnessForDutyCertification, "HRFitnessForDutyCertification", "health_safety", "health_safety")


class HRWorkersCompClaimServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRWorkersCompClaim, "HRWorkersCompClaim", "health_safety", "health_safety")

    def transition_status(self, claim_id: UUID, organization_id: UUID, status: str, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            claim = db.query(HRWorkersCompClaim).filter(
                HRWorkersCompClaim.id == claim_id,
                HRWorkersCompClaim.organization_id == organization_id,
                HRWorkersCompClaim.is_deleted == False
            ).first()
            if not claim:
                raise ValueError("Workers comp claim not found")
                
            old_status = claim.status
            claim.status = status
            claim.touch(updated_by=actor_id)
            db.add(claim)
            db.flush()
            
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="TRANSITION_CLAIM_STATUS",
                entity_name="HRWorkersCompClaim",
                entity_id=claim.id,
                old_values={"status": old_status},
                new_values={"status": status}
            )
            db.commit()
            return self._to_dict(claim)


class HRErgonomicAssessmentRequestServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRErgonomicAssessmentRequest, "HRErgonomicAssessmentRequest", "health_safety", "health_safety")


class HREAPReferralServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HREAPReferral, "HREAPReferral", "health_safety", "health_safety")


hr_safety_incident_service = HRSafetyIncidentServiceStub()
hr_occupational_health_case_service = HROccupationalHealthCaseServiceStub()
hr_rehab_case_service = HRRehabCaseServiceStub()
hr_return_to_work_plan_service = HRReturnToWorkPlanServiceStub()
hr_accommodation_request_service = HRAccommodationRequestServiceStub()
hr_fitness_for_duty_certification_service = HRFitnessForDutyCertificationServiceStub()
hr_workers_comp_claim_service = HRWorkersCompClaimServiceStub()
hr_ergonomic_assessment_request_service = HRErgonomicAssessmentRequestServiceStub()
hr_eap_referral_service = HREAPReferralServiceStub()


class HRGrievanceServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRGrievance, "HRGrievance", "employee_relations", "employee_relations")


class HRERCaseServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRERCase, "HRERCase", "employee_relations", "employee_relations")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                # Grievance linkage
                grievance_id = data.get("grievance_id")
                if grievance_id:
                    # Update grievance status to 'Under Investigation'
                    g = db.query(HRGrievance).filter(
                        HRGrievance.id == grievance_id,
                        HRGrievance.organization_id == organization_id,
                        HRGrievance.is_deleted == False
                    ).first()
                    if g:
                        g.status = "Under Investigation"
                        g.touch(updated_by=created_by)
                        db.add(g)

                obj = HRERCase(
                    organization_id=organization_id,
                    created_by=created_by,
                    updated_by=created_by,
                    **data
                )
                db.add(obj)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_ER_CASE",
                    entity_name="HRERCase",
                    entity_id=obj.id,
                    new_values={"status": obj.status}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            res = self.get_by_id(obj.id, organization_id)
            if res is None:
                raise ValueError("Failed to retrieve created ER case.")
            return res

    def transition_status(self, case_id: UUID, organization_id: UUID, status: str, actor_id: UUID, resolution_summary: Optional[str] = None) -> Dict[str, Any]:
        with SessionLocal() as db:
            case = db.query(HRERCase).filter(
                HRERCase.id == case_id,
                HRERCase.organization_id == organization_id,
                HRERCase.is_deleted == False
            ).first()
            if not case:
                raise ValueError("ER Case not found")

            old_status = case.status
            case.status = status
            if resolution_summary is not None:
                case.resolution_summary = resolution_summary
            case.touch(updated_by=actor_id)
            db.add(case)

            # If case is Closed/Resolved, and linked to grievance, resolve grievance
            if status in ["Resolved", "Closed"] and case.grievance_id:
                g = db.query(HRGrievance).filter(
                    HRGrievance.id == case.grievance_id,
                    HRGrievance.organization_id == organization_id,
                    HRGrievance.is_deleted == False
                ).first()
                if g:
                    g.status = status
                    g.touch(updated_by=actor_id)
                    db.add(g)

            db.flush()

            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="TRANSITION_ER_CASE_STATUS",
                entity_name="HRERCase",
                entity_id=case.id,
                old_values={"status": old_status},
                new_values={"status": status}
            )
            db.commit()
            return self._to_dict(case)


class HRDisciplinaryActionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRDisciplinaryAction, "HRDisciplinaryAction", "employee_relations", "employee_relations")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            employee_id = data.get("employee_id")
            action_type = data.get("action_type")

            # Soft warning logic for termination without prior warnings
            warning_msg = None
            if action_type == "Termination" and employee_id:
                prior = db.query(HRDisciplinaryAction).filter(
                    HRDisciplinaryAction.employee_id == employee_id,
                    HRDisciplinaryAction.organization_id == organization_id,
                    HRDisciplinaryAction.is_deleted == False
                ).first()
                if not prior:
                    warning_msg = "Termination issued without prior warnings on record"

            db.begin_nested()
            try:
                obj = HRDisciplinaryAction(
                    organization_id=organization_id,
                    created_by=created_by,
                    updated_by=created_by,
                    **data
                )
                db.add(obj)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_DISCIPLINARY_ACTION",
                    entity_name="HRDisciplinaryAction",
                    entity_id=obj.id,
                    new_values={"action_type": obj.action_type}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            res = self.get_by_id(obj.id, organization_id)
            if res is None:
                raise ValueError("Failed to retrieve created disciplinary action.")
            if warning_msg:
                res["warning"] = warning_msg
            return res


class HRInvestigationRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRInvestigationRecord, "HRInvestigationRecord", "employee_relations", "employee_relations")


class HRUnionRelationsRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRUnionRelationsRecord, "HRUnionRelationsRecord", "employee_relations", "employee_relations")


class HRWhistleblowerReportServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRWhistleblowerReport, "HRWhistleblowerReport", "employee_relations", "employee_relations")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        data_copy = dict(data)
        data_copy.pop("anonymity_requested", None)
        return super().create(organization_id, data_copy, created_by)


class HRComplianceObligationServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRComplianceObligation, "HRComplianceObligation", "compliance", "compliance")

    def _sync_pack_driven_obligations(self, organization_id: UUID, db):
        # We query legal entities under this organization
        entities = db.query(HRLegalEntity).filter(
            HRLegalEntity.organization_id == organization_id,
            HRLegalEntity.is_deleted == False
        ).all()
        for le in entities:
            # Find compliance pack for le.country_code
            pack = db.query(HRCompliancePack).filter(
                sa.or_(HRCompliancePack.organization_id == organization_id, HRCompliancePack.organization_id == None),
                HRCompliancePack.country_code == le.country_code,
                HRCompliancePack.is_deleted == False
            ).first()
            if not pack:
                continue

            templates = db.query(HRPackFilingTemplate).filter(
                HRPackFilingTemplate.pack_id == pack.id,
                HRPackFilingTemplate.is_deleted == False
            ).all()

            for temp in templates:
                # Check if there is an obligation for this entity/template in hr_compliance_obligations
                existing = db.query(HRComplianceObligation).filter(
                    HRComplianceObligation.organization_id == organization_id,
                    HRComplianceObligation.pack_filing_template_id == temp.id,
                    HRComplianceObligation.is_deleted == False
                ).first()
                if not existing:
                    today = date.today()
                    if temp.recurrence == "Monthly":
                        if today.month == 12:
                            due = date(today.year + 1, 1, 15)
                        else:
                            due = date(today.year, today.month + 1, 15)
                    elif temp.recurrence == "Quarterly":
                        quarter_month = ((today.month - 1) // 3 + 1) * 3
                        if quarter_month >= 12:
                            due = date(today.year + 1, 1, 15)
                        else:
                            due = date(today.year, quarter_month + 1, 15)
                    else: # Annual
                        due = date(today.year, 12, 31)

                    ob = HRComplianceObligation(
                        organization_id=organization_id,
                        country_code=le.country_code,
                        obligation_name=temp.filing_name,
                        recurrence_rule=temp.recurrence,
                        next_due_date=due,
                        pack_filing_template_id=temp.id
                    )
                    db.add(ob)
        db.flush()

    def list(self, organization_id: UUID, query) -> Dict[str, Any]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                self._sync_pack_driven_obligations(organization_id, db)
                db.commit()
            except Exception:
                db.rollback()
        return super().list(organization_id, query)

    def get_by_id(self, entity_id: UUID, organization_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                self._sync_pack_driven_obligations(organization_id, db)
                db.commit()
            except Exception:
                db.rollback()
        return super().get_by_id(entity_id, organization_id)


class HRComplianceCompletionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRComplianceCompletion, "HRComplianceCompletion", "compliance", "compliance")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            obligation_id = data.get("obligation_id")
            if not obligation_id:
                raise ValueError("Obligation ID is required")

            obligation = db.query(HRComplianceObligation).filter(
                HRComplianceObligation.id == obligation_id,
                HRComplianceObligation.organization_id == organization_id,
                HRComplianceObligation.is_deleted == False
            ).first()
            if not obligation:
                raise ValueError("Compliance obligation not found")

            # Recurrence rollover logic
            orig_due_date = obligation.next_due_date
            if obligation.recurrence_rule == "Monthly":
                # Rollover by 1 month
                try:
                    new_month = orig_due_date.month + 1
                    new_year = orig_due_date.year
                    if new_month > 12:
                        new_month = 1
                        new_year += 1
                    obligation.next_due_date = date(new_year, new_month, orig_due_date.day)
                except ValueError:
                    obligation.next_due_date = orig_due_date + timedelta(days=30)
            elif obligation.recurrence_rule == "Annual":
                try:
                    obligation.next_due_date = date(orig_due_date.year + 1, orig_due_date.month, orig_due_date.day)
                except ValueError:
                    # leap year exception (Feb 29)
                    obligation.next_due_date = date(orig_due_date.year + 1, 2, 28)

            db.begin_nested()
            try:
                obj = HRComplianceCompletion(
                    organization_id=organization_id,
                    created_by=created_by,
                    updated_by=created_by,
                    **data
                )
                db.add(obj)
                db.add(obligation)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_COMPLIANCE_COMPLETION",
                    entity_name="HRComplianceCompletion",
                    entity_id=obj.id,
                    new_values={"period_covered": obj.period_covered, "next_due_date": obligation.next_due_date.isoformat()}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            res = self.get_by_id(obj.id, organization_id)
            if res is None:
                raise ValueError("Failed to retrieve created compliance completion.")
            return res


class HREEOPrivacyRequestServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HREEOPrivacyRequest, "HREEOPrivacyRequest", "compliance", "compliance")

    def fulfill_request(self, request_id: UUID, organization_id: UUID, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            req = db.query(HREEOPrivacyRequest).filter(
                HREEOPrivacyRequest.id == request_id,
                HREEOPrivacyRequest.organization_id == organization_id,
                HREEOPrivacyRequest.is_deleted == False
            ).first()
            if not req:
                raise ValueError("EEO/Privacy Request not found")

            req.status = "Fulfilled"
            req.fulfilled_at = datetime.now(timezone.utc)
            req.touch(updated_by=actor_id)
            db.add(req)
            db.flush()

            fulfilled_at_str = req.fulfilled_at.isoformat() if req.fulfilled_at is not None else ""
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="FULFILL_EEO_PRIVACY_REQUEST",
                entity_name="HREEOPrivacyRequest",
                entity_id=req.id,
                new_values={"status": "Fulfilled", "fulfilled_at": fulfilled_at_str}
            )
            db.commit()
            return self._to_dict(req)


class HRWorkAuthorizationRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRWorkAuthorizationRecord, "HRWorkAuthorizationRecord", "compliance", "compliance")


class HRSurveyDefinitionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRSurveyDefinition, "HRSurveyDefinition", "engagement", "engagement")


class HRSurveyResponseServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRSurveyResponse, "HRSurveyResponse", "engagement", "engagement")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            survey_id = data.get("survey_id")
            if not survey_id:
                raise ValueError("Survey ID is required")

            # Check if survey definition is anonymous
            survey = db.query(HRSurveyDefinition).filter(
                HRSurveyDefinition.id == UUID(str(survey_id)),
                HRSurveyDefinition.organization_id == organization_id,
                HRSurveyDefinition.is_deleted == False
            ).first()
            if not survey:
                raise ValueError("Survey definition not found")

            data_copy = dict(data)
            # Schema-level guarantee: do not store employee_id if anonymous
            if survey.is_anonymous:
                data_copy["employee_id"] = None
            else:
                if "employee_id" not in data_copy:
                    data_copy["employee_id"] = created_by

            obj = HRSurveyResponse(
                organization_id=organization_id,
                created_by=created_by,
                updated_by=created_by,
                **data_copy
            )
            db.add(obj)
            db.flush()

            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=created_by,
                action="SUBMIT_SURVEY_RESPONSE",
                entity_name="HRSurveyResponse",
                entity_id=obj.id,
                new_values={"anonymous": survey.is_anonymous}
            )
            db.commit()
            return self._to_dict(obj)


class HRKudosRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRKudosRecord, "HRKudosRecord", "engagement", "engagement")


class HRHelpdeskTicketServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRHelpdeskTicket, "HRHelpdeskTicket", "helpdesk", "helpdesk")


class HRVisaRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRVisaRecord, "HRVisaRecord", "mobility", "mobility")


class HRRelocationRequestServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRRelocationRequest, "HRRelocationRequest", "mobility", "mobility")


class HRBenefitPlanServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRBenefitPlan, "HRBenefitPlan", "benefits", "benefits")


class HRBenefitEnrollmentServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRBenefitEnrollment, "HRBenefitEnrollment", "benefits", "benefits")


class HRContingentWorkerServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRContingentWorker, "HRContingentWorker", "contractors", "contractors")

    def convert_to_employee(self, worker_id: UUID, organization_id: UUID, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            worker = db.query(HRContingentWorker).filter(
                HRContingentWorker.id == worker_id,
                HRContingentWorker.organization_id == organization_id,
                HRContingentWorker.is_deleted == False
            ).first()
            if not worker:
                raise ValueError("Contingent worker not found")
            if worker.status == "Converted":
                raise ValueError("Contingent worker already converted")

            from app.security.authentication.hash import hash_password
            default_password_hash = hash_password("password123")

            emp_role = db.query(Role).filter(
                Role.organization_id == organization_id,
                Role.name == "Employee",
                Role.is_deleted == False
            ).first()

            emp = Employee(
                organization_id=organization_id,
                first_name=worker.name.split()[0] if worker.name else "Firstname",
                last_name=worker.name.split()[1] if worker.name and len(worker.name.split()) > 1 else "Lastname",
                email=worker.email,
                password_hash=default_password_hash,
                is_active=True
            )
            db.add(emp)
            db.flush()

            if emp_role:
                from app.database.models.auth import employee_roles
                db.execute(employee_roles.insert().values(
                    employee_id=emp.id,
                    role_id=emp_role.id,
                    organization_id=organization_id
                ))

            worker.status = "Converted"
            worker.converted_employee_id = emp.id
            worker.touch(updated_by=actor_id)
            db.add(worker)
            db.flush()

            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="CONVERT_CONTINGENT_WORKER_TO_EMPLOYEE",
                entity_name="HRContingentWorker",
                entity_id=worker.id,
                new_values={"status": "Converted", "employee_id": str(emp.id)}
            )
            db.commit()
            return self._to_dict(worker)


class HRStatementOfWorkServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRStatementOfWork, "HRStatementOfWork", "contractors", "contractors")


class HRFleetVehicleServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRFleetVehicle, "HRFleetVehicle", "fleet", "fleet")


class HRFleetMaintenanceRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRFleetMaintenanceRecord, "HRFleetMaintenanceRecord", "fleet", "fleet")


class HRLegalEntityServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRLegalEntity, "HRLegalEntity", "compliance", "compliance_pack")


class HREmployeeStatutoryIDServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HREmployeeStatutoryID, "HREmployeeStatutoryID", "compliance", "compliance_pack")

    def create(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        from app.security.encryption.sensitive import encrypt_value
        if "id_value" in data:
            data = data.copy()
            data["id_value"] = encrypt_value(data["id_value"])
        return super().create(organization_id, data, created_by)

    def update(self, entity_id: UUID, organization_id: UUID, data: Dict[str, Any], updated_by: UUID) -> Optional[Dict[str, Any]]:
        from app.security.encryption.sensitive import encrypt_value
        if "id_value" in data:
            data = data.copy()
            data["id_value"] = encrypt_value(data["id_value"])
        return super().update(entity_id, organization_id, data, updated_by)

    def get_decrypted(self, entity_id: UUID, organization_id: UUID) -> Optional[Dict[str, Any]]:
        record = self.get_by_id(entity_id, organization_id)
        if not record:
            return None
        from app.security.encryption.sensitive import decrypt_value
        record = record.copy()
        if record.get("id_value"):
            record["id_value"] = decrypt_value(record["id_value"])
        return record


class HRCompliancePackServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRCompliancePack, "HRCompliancePack", "compliance", "compliance_pack")

    def generate_wage_register(self, organization_id: UUID, pay_period: str) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(HRPayslip).join(HRPayrollRun, HRPayslip.payroll_run_id == HRPayrollRun.id).filter(
                HRPayrollRun.organization_id == organization_id,
                HRPayrollRun.pay_period == pay_period,
                HRPayrollRun.run_status == "Completed",
                HRPayrollRun.is_deleted == False,
                HRPayslip.is_deleted == False
            )
            payslips = q.all()
            results = []
            for ps in payslips:
                emp = ps.employee
                results.append({
                    "employee_id": str(emp.id),
                    "employee_name": f"{emp.first_name} {emp.last_name}",
                    "email": emp.email,
                    "basic": float(ps.basic),
                    "hra": float(ps.hra),
                    "allowances": float(ps.allowances),
                    "gross_pay": float(ps.gross_pay),
                    "pf_amount": float(ps.pf_amount),
                    "employer_pf_amount": float(ps.employer_pf_amount),
                    "esi_amount": float(ps.esi_amount),
                    "employer_esi_amount": float(ps.employer_esi_amount),
                    "pt_amount": float(ps.pt_amount),
                    "lwf_amount": float(ps.lwf_amount),
                    "tds_amount": float(ps.tds_amount),
                    "garnishments_amount": float(ps.garnishments_amount),
                    "bonus_amount": float(ps.bonus_amount),
                    "gratuity_provision": float(ps.gratuity_provision),
                    "total_deductions": float(ps.total_deductions),
                    "net_pay": float(ps.net_pay),
                    "currency": ps.currency
                })
            return results

    def generate_attendance_register(self, organization_id: UUID, pay_period: str) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            from app.database.models.hr import Attendance
            year, month = map(int, pay_period.split("-"))
            start_date = date(year, month, 1)
            import calendar
            _, last_day = calendar.monthrange(year, month)
            end_date = date(year, month, last_day)
            
            q = db.query(Attendance).filter(
                Attendance.organization_id == organization_id,
                Attendance.date >= start_date,
                Attendance.date <= end_date,
                Attendance.is_deleted == False
            )
            attendances = q.all()
            
            by_employee = {}
            for att in attendances:
                emp_id = str(att.employee_id)
                if emp_id not in by_employee:
                    emp = att.employee
                    by_employee[emp_id] = {
                        "employee_id": emp_id,
                        "employee_name": f"{emp.first_name} {emp.last_name}",
                        "present_days": 0,
                        "absent_days": 0,
                        "leave_days": 0,
                        "dates": {}
                    }
                status = att.status
                by_employee[emp_id]["dates"][str(att.date)] = status
                if status == "Present":
                    by_employee[emp_id]["present_days"] += 1
                elif status == "Absent":
                    by_employee[emp_id]["absent_days"] += 1
                elif status == "On Leave":
                    by_employee[emp_id]["leave_days"] += 1
                    
            return list(by_employee.values())

    def generate_epf_register(self, organization_id: UUID, pay_period: str) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            q = db.query(HRPayslip).join(HRPayrollRun, HRPayslip.payroll_run_id == HRPayrollRun.id).filter(
                HRPayrollRun.organization_id == organization_id,
                HRPayrollRun.pay_period == pay_period,
                HRPayrollRun.run_status == "Completed",
                HRPayrollRun.is_deleted == False,
                HRPayslip.is_deleted == False
            )
            payslips = q.all()
            results = []
            from app.security.encryption.sensitive import decrypt_value
            for ps in payslips:
                emp = ps.employee
                uan_record = db.query(HREmployeeStatutoryID).filter(
                    HREmployeeStatutoryID.employee_id == emp.id,
                    HREmployeeStatutoryID.id_type == "UAN",
                    HREmployeeStatutoryID.is_deleted == False
                ).first()
                uan = decrypt_value(uan_record.id_value) if uan_record else "N/A"
                
                results.append({
                    "employee_id": str(emp.id),
                    "employee_name": f"{emp.first_name} {emp.last_name}",
                    "uan": uan,
                    "wages_basic": float(ps.basic),
                    "employee_share_12": float(ps.pf_amount),
                    "employer_share_12": float(ps.employer_pf_amount)
                })
            return results

    def generate_filing_document(self, organization_id: UUID, pack_id: UUID, period: str, legal_entity_id: UUID, actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            pack = db.query(HRCompliancePack).filter(
                HRCompliancePack.id == pack_id,
                HRCompliancePack.organization_id == organization_id,
                HRCompliancePack.is_deleted == False
            ).first()
            if not pack:
                pack = db.query(HRCompliancePack).filter(
                    HRCompliancePack.id == pack_id,
                    HRCompliancePack.organization_id == None,
                    HRCompliancePack.is_deleted == False
                ).first()
            if not pack:
                raise ValueError("Compliance pack not found")
                
            le = db.query(HRLegalEntity).filter(
                HRLegalEntity.id == legal_entity_id,
                HRLegalEntity.organization_id == organization_id,
                HRLegalEntity.is_deleted == False
            ).first()
            if not le:
                raise ValueError("Legal entity not found")
                
            templates = db.query(HRPackFilingTemplate).filter(
                HRPackFilingTemplate.pack_id == pack.id,
                HRPackFilingTemplate.is_deleted == False
            ).all()
            
            filings = []
            for temp in templates:
                filings.append({
                    "template_id": str(temp.id),
                    "filing_name": temp.filing_name,
                    "recurrence": temp.recurrence,
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "period": period,
                    "legal_entity": le.entity_name,
                    "country": pack.country_code,
                    "content": {
                        "header": {
                            "entity_name": le.entity_name,
                            "statutory_ids": le.statutory_ids,
                            "period": period
                        },
                        "records_count": 0,
                        "meta": temp.format_reference
                    }
                })
                
            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="GENERATE_STATUTORY_FILING",
                entity_name="HRCompliancePack",
                entity_id=pack.id,
                new_values={"period": period, "legal_entity_id": str(legal_entity_id)}
            )
            db.commit()
            return {"status": "success", "filings": filings}


class HRPackStatutoryRuleServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPackStatutoryRule, "HRPackStatutoryRule", "compliance", "compliance_pack")


class HRPackLeaveTypeServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPackLeaveType, "HRPackLeaveType", "compliance", "compliance_pack")


class HRPackFilingTemplateServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPackFilingTemplate, "HRPackFilingTemplate", "compliance", "compliance_pack")


hr_grievance_service = HRGrievanceServiceStub()
hr_er_case_service = HRERCaseServiceStub()
hr_disciplinary_action_service = HRDisciplinaryActionServiceStub()
hr_investigation_record_service = HRInvestigationRecordServiceStub()
hr_union_relations_record_service = HRUnionRelationsRecordServiceStub()
hr_whistleblower_report_service = HRWhistleblowerReportServiceStub()
hr_compliance_obligation_service = HRComplianceObligationServiceStub()
hr_compliance_completion_service = HRComplianceCompletionServiceStub()
hr_eeo_privacy_request_service = HREEOPrivacyRequestServiceStub()
hr_work_authorization_record_service = HRWorkAuthorizationRecordServiceStub()

hr_survey_definition_service = HRSurveyDefinitionServiceStub()
hr_survey_response_service = HRSurveyResponseServiceStub()
hr_kudos_record_service = HRKudosRecordServiceStub()
hr_helpdesk_ticket_service = HRHelpdeskTicketServiceStub()
hr_visa_record_service = HRVisaRecordServiceStub()
hr_relocation_request_service = HRRelocationRequestServiceStub()
hr_benefit_plan_service = HRBenefitPlanServiceStub()
hr_benefit_enrollment_service = HRBenefitEnrollmentServiceStub()
hr_contingent_worker_service = HRContingentWorkerServiceStub()
hr_statement_of_work_service = HRStatementOfWorkServiceStub()
hr_fleet_vehicle_service = HRFleetVehicleServiceStub()
hr_fleet_maintenance_record_service = HRFleetMaintenanceRecordServiceStub()

hr_legal_entity_service = HRLegalEntityServiceStub()
hr_employee_statutory_id_service = HREmployeeStatutoryIDServiceStub()
hr_compliance_pack_service = HRCompliancePackServiceStub()
hr_pack_statutory_rule_service = HRPackStatutoryRuleServiceStub()
hr_pack_leave_type_service = HRPackLeaveTypeServiceStub()
hr_pack_filing_template_service = HRPackFilingTemplateServiceStub()


# ----------------- TALENT & COMPLIANCE SERVICE STUBS -----------------

from app.database.models.talent_lifecycle_compliance import (
    HRPoshCommitteeMember,
    HRPoshComplaint,
    HRPoshComplaintCommitteeMember,
    HRPoshAnnualTraining,
    HRContractLabourEngagement,
    HRDpdpConsentRecord,
    HRDpdpBreachLog,
    HRJobGrade,
    HRJobFamily,
    HRSkill,
    HRDesignationSkill,
    HREmployeeSkill,
    HRBackgroundVerificationCheck,
)

class HRPoshCommitteeMemberServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPoshCommitteeMember, "HRPoshCommitteeMember", "compliance", "talent_compliance")

    def check_committee_constitution(self, legal_entity_id: UUID, organization_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            emp_count = db.query(Employee).filter(
                Employee.legal_entity_id == legal_entity_id,
                Employee.organization_id == organization_id,
                Employee.is_deleted == False
            ).count()
            
            if emp_count < 10:
                return {"status": "Compliant", "reason": "Legal entity has less than 10 employees (POSH committee not mandatory for under 10).", "emp_count": emp_count}
                
            members = db.query(HRPoshCommitteeMember).filter(
                HRPoshCommitteeMember.legal_entity_id == legal_entity_id,
                HRPoshCommitteeMember.organization_id == organization_id,
                HRPoshCommitteeMember.is_deleted == False
            ).all()
            
            has_presiding = any(m.role_on_committee == "Presiding Officer" for m in members)
            member_count = sum(1 for m in members if m.role_on_committee == "Member")
            has_external = any(m.role_on_committee == "External Member" for m in members)
            
            issues = []
            if not has_presiding:
                issues.append("Missing Presiding Officer")
            if member_count < 2:
                issues.append(f"Insufficient employee members (have {member_count}, need at least 2)")
            if not has_external:
                issues.append("Missing External Member")
                
            if issues:
                return {
                    "status": "Non-Compliant",
                    "reason": f"Committee is not properly constituted: {', '.join(issues)}",
                    "emp_count": emp_count,
                    "members_count": len(members)
                }
            return {
                "status": "Compliant",
                "reason": "Committee is properly constituted.",
                "emp_count": emp_count,
                "members_count": len(members)
            }


class HRPoshComplaintServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPoshComplaint, "HRPoshComplaint", "compliance", "talent_compliance")

    def create_complaint(self, organization_id: UUID, data: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                from datetime import timedelta
                filed_at = datetime.now(timezone.utc)
                inquiry_deadline = (filed_at + timedelta(days=90)).date()
                
                filed_by_str = data.get("filed_by")
                filed_by = UUID(filed_by_str) if filed_by_str else None
                is_anonymous = data.get("is_anonymous", False)
                if is_anonymous:
                    filed_by = None
                
                resp_str = data.get("respondent_employee_id")
                if not resp_str:
                    raise ValueError("respondent_employee_id is required")
                respondent_employee_id = UUID(resp_str)
                
                obj = self.model_class(
                    organization_id=organization_id,
                    created_by=actor_id,
                    updated_by=actor_id,
                    filed_by=filed_by,
                    is_anonymous=is_anonymous,
                    respondent_employee_id=respondent_employee_id,
                    filed_at=filed_at,
                    status="Received",
                    inquiry_deadline=inquiry_deadline,
                    outcome=data.get("outcome")
                )
                db.add(obj)
                db.flush()
                
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="CREATE_POSH_COMPLAINT",
                    entity_name="HRPoshComplaint",
                    entity_id=obj.id,
                    new_values={"status": "Received"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(obj)

    def assign_committee(self, complaint_id: UUID, committee_member_ids: List[UUID], organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                complaint = db.query(HRPoshComplaint).filter(
                    HRPoshComplaint.id == complaint_id,
                    HRPoshComplaint.organization_id == organization_id,
                    HRPoshComplaint.is_deleted == False
                ).first()
                if not complaint:
                    return None
                
                # Delete existing mappings
                db.query(HRPoshComplaintCommitteeMember).filter(
                    HRPoshComplaintCommitteeMember.complaint_id == complaint_id,
                    HRPoshComplaintCommitteeMember.organization_id == organization_id
                ).delete()
                
                # Add new mappings
                for mem_id in committee_member_ids:
                    link = HRPoshComplaintCommitteeMember(
                        organization_id=organization_id,
                        complaint_id=complaint_id,
                        employee_id=mem_id,
                        created_by=actor_id,
                        updated_by=actor_id
                    )
                    db.add(link)
                
                complaint.status = "Inquiry"
                complaint.touch(updated_by=actor_id)
                db.add(complaint)
                db.flush()
                
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="ASSIGN_POSH_INQUIRY_COMMITTEE",
                    entity_name="HRPoshComplaint",
                    entity_id=complaint_id,
                    new_values={"members_count": len(committee_member_ids), "status": "Inquiry"}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(complaint)


class HRPoshComplaintCommitteeMemberServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPoshComplaintCommitteeMember, "HRPoshComplaintCommitteeMember", "compliance", "talent_compliance")


class HRPoshAnnualTrainingServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRPoshAnnualTraining, "HRPoshAnnualTraining", "compliance", "talent_compliance")


class HRContractLabourEngagementServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRContractLabourEngagement, "HRContractLabourEngagement", "compliance", "talent_compliance")

    def check_clra_applicability(self, legal_entity_id: UUID, organization_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            engagements = db.query(HRContractLabourEngagement).filter(
                HRContractLabourEngagement.legal_entity_id == legal_entity_id,
                HRContractLabourEngagement.organization_id == organization_id,
                HRContractLabourEngagement.is_deleted == False
            ).all()
            
            total_workers = sum(e.workers_count for e in engagements)
            is_applicable = total_workers >= 20
            
            return {
                "total_workers": total_workers,
                "clra_applicable": is_applicable,
                "reason": "CLRA is applicable (20+ contract workers engaged)" if is_applicable else "CLRA is not applicable (less than 20 contract workers engaged)"
            }


class HRDpdpConsentRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRDpdpConsentRecord, "HRDpdpConsentRecord", "compliance", "talent_compliance")

    def withdraw_consent(self, consent_id: UUID, organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                rec = db.query(HRDpdpConsentRecord).filter(
                    HRDpdpConsentRecord.id == consent_id,
                    HRDpdpConsentRecord.organization_id == organization_id,
                    HRDpdpConsentRecord.is_deleted == False
                ).first()
                if not rec:
                    return None
                
                rec.withdrawn_at = datetime.now(timezone.utc)
                rec.touch(updated_by=actor_id)
                db.add(rec)
                db.flush()
                
                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="WITHDRAW_DPDP_CONSENT",
                    entity_name="HRDpdpConsentRecord",
                    entity_id=consent_id,
                    new_values={"consent_purpose": rec.consent_purpose, "withdrawn_at": rec.withdrawn_at.isoformat() if rec.withdrawn_at else None}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(rec)


class HRDpdpBreachLogServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRDpdpBreachLog, "HRDpdpBreachLog", "compliance", "talent_compliance")


class HRJobGradeServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRJobGrade, "HRJobGrade", "employee", "job_architecture")


class HRJobFamilyServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRJobFamily, "HRJobFamily", "employee", "job_architecture")


class HRSkillServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRSkill, "HRSkill", "employee", "job_architecture")


class HRDesignationSkillServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRDesignationSkill, "HRDesignationSkill", "employee", "job_architecture")


class HREmployeeSkillServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HREmployeeSkill, "HREmployeeSkill", "employee", "job_architecture")


class HRBackgroundVerificationCheckServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRBackgroundVerificationCheck, "HRBackgroundVerificationCheck", "compliance", "talent_compliance")


hr_posh_committee_member_service = HRPoshCommitteeMemberServiceStub()
hr_posh_complaint_service = HRPoshComplaintServiceStub()
hr_posh_complaint_committee_member_service = HRPoshComplaintCommitteeMemberServiceStub()
hr_posh_annual_training_service = HRPoshAnnualTrainingServiceStub()
hr_contract_labour_engagement_service = HRContractLabourEngagementServiceStub()
hr_dpdp_consent_record_service = HRDpdpConsentRecordServiceStub()
hr_dpdp_breach_log_service = HRDpdpBreachLogServiceStub()
hr_job_grade_service = HRJobGradeServiceStub()
hr_job_family_service = HRJobFamilyServiceStub()
hr_skill_service = HRSkillServiceStub()
hr_designation_skill_service = HRDesignationSkillServiceStub()
hr_employee_skill_service = HREmployeeSkillServiceStub()
hr_background_verification_check_service = HRBackgroundVerificationCheckServiceStub()

class HRLoaCaseServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRLoaCase, "HRLoaCase", "loa", "talent_compliance")

    def _to_dict(self, obj) -> Dict[str, Any]:
        res = super()._to_dict(obj)
        from app.security.context import current_user_ctx
        user = current_user_ctx.get()
        if user:
            is_privileged = any(r.name in ["Health & Safety Officer", "Administrator", "Ethics/Compliance Officer"] for r in user.roles)
            is_subject = str(obj.employee_id) == str(user.id)
            if not is_privileged and not is_subject:
                # Mask medical details for manager
                res["loa_type"] = "[MASKED]"
                res["linked_rehab_case_id"] = None
        return res

    def create_loa_case(self, organization_id: UUID, data: Dict[str, Any], created_by: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            # 1. Validation for Maternity Benefit statutory minimum
            loa_type = data.get("loa_type")
            start_date_str = data.get("start_date")
            expected_end_date_str = data.get("expected_end_date")
            leave_id = data.get("leave_id")

            if loa_type == "Statutory-Protected" and leave_id:
                # Check underlying Maternity leave record if applicable
                leave = db.query(Leave).filter(
                    Leave.id == UUID(str(leave_id)),
                    Leave.organization_id == organization_id,
                    Leave.is_deleted == False
                ).first()
                if leave and leave.leave_type.lower() == "maternity":
                    # Check start_date and expected_end_date duration
                    if start_date_str and expected_end_date_str:
                        s_dt = date.fromisoformat(start_date_str) if isinstance(start_date_str, str) else start_date_str
                        e_dt = date.fromisoformat(expected_end_date_str) if isinstance(expected_end_date_str, str) else expected_end_date_str
                        duration_days = (e_dt - s_dt).days
                        if duration_days < 182:
                            raise ValueError("Maternity leave case must satisfy the 182-day statutory minimum duration")

            db.begin_nested()
            try:
                # Parse Dates if string
                data_copy = dict(data)
                for k in ["start_date", "expected_end_date", "actual_end_date"]:
                    if k in data_copy and isinstance(data_copy[k], str):
                        data_copy[k] = date.fromisoformat(data_copy[k])
                
                obj = HRLoaCase(
                    organization_id=organization_id,
                    created_by=created_by,
                    updated_by=created_by,
                    **data_copy
                )
                db.add(obj)
                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=created_by,
                    action="CREATE_LOA_CASE",
                    entity_name="HRLoaCase",
                    entity_id=obj.id,
                    new_values={"loa_type": obj.loa_type, "status": obj.status}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e

            res = self.get_by_id(obj.id, organization_id)
            if res is None:
                raise ValueError("Failed to retrieve created LOA Case")
            return res

class HRLoaDocumentationServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRLoaDocumentation, "HRLoaDocumentation", "loa", "talent_compliance")

class HRLoaExtensionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRLoaExtension, "HRLoaExtension", "loa", "talent_compliance")

    def _to_dict(self, obj) -> Dict[str, Any]:
        res = super()._to_dict(obj)
        from app.security.context import current_user_ctx
        user = current_user_ctx.get()
        if user:
            is_privileged = any(r.name in ["Health & Safety Officer", "Administrator", "Ethics/Compliance Officer"] for r in user.roles)
            with SessionLocal() as db:
                case = db.query(HRLoaCase).filter(HRLoaCase.id == obj.loa_case_id).first()
                is_subject = case and str(case.employee_id) == str(user.id)
            if not is_privileged and not is_subject:
                # Mask reason for manager
                res["reason"] = "[MASKED]"
        return res

    def approve_extension(self, extension_id: UUID, organization_id: UUID, actor_id: UUID) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            db.begin_nested()
            try:
                ext = db.query(HRLoaExtension).filter(
                    HRLoaExtension.id == extension_id,
                    HRLoaExtension.organization_id == organization_id,
                    HRLoaExtension.is_deleted == False
                ).first()
                if not ext:
                    return None

                ext.approved = True
                ext.approved_by = actor_id
                ext.touch(updated_by=actor_id)
                db.add(ext)

                # Update linked LOA Case
                case = db.query(HRLoaCase).filter(
                    HRLoaCase.id == ext.loa_case_id,
                    HRLoaCase.organization_id == organization_id,
                    HRLoaCase.is_deleted == False
                ).first()
                if case:
                    if isinstance(ext.requested_new_end_date, str):
                        case.expected_end_date = date.fromisoformat(ext.requested_new_end_date)
                    else:
                        case.expected_end_date = ext.requested_new_end_date
                    case.status = "Extended"
                    case.touch(updated_by=actor_id)
                    db.add(case)

                db.flush()

                create_audit_entry(
                    db=db,
                    organization_id=organization_id,
                    actor_id=actor_id,
                    action="APPROVE_LOA_EXTENSION",
                    entity_name="HRLoaExtension",
                    entity_id=extension_id,
                    new_values={"approved": True, "new_end_date": str(ext.requested_new_end_date)}
                )
                db.commit()
            except Exception as e:
                db.rollback()
                raise e
            return self._to_dict(ext)

hr_loa_case_service = HRLoaCaseServiceStub()
hr_loa_documentation_service = HRLoaDocumentationServiceStub()
hr_loa_extension_service = HRLoaExtensionServiceStub()


class HRCustomFieldDefinitionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRCustomFieldDefinition, "HRCustomFieldDefinition", "self_service_admin", "self_service_admin")


class HRCustomFieldValueServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRCustomFieldValue, "HRCustomFieldValue", "self_service_admin", "self_service_admin")

    def set_value(self, organization_id: UUID, payload: Dict[str, Any], actor_id: UUID) -> Dict[str, Any]:
        definition_id = UUID(payload["definition_id"])
        record_id = UUID(payload["record_id"])
        val_str = payload.get("field_value")

        def input_val():
            if not definition_id or not record_id:
                raise BusinessRuleValidationException("definition_id and record_id are required.")

        def business_val():
            with SessionLocal() as db:
                from app.database.models.admin_config import HRCustomFieldDefinition
                defn = db.query(HRCustomFieldDefinition).filter(
                    HRCustomFieldDefinition.organization_id == organization_id,
                    HRCustomFieldDefinition.id == definition_id,
                    HRCustomFieldDefinition.is_deleted == False
                ).first()
                if not defn:
                    raise BusinessRuleValidationException("Custom field definition not found.")
                
                if defn.required and (val_str is None or val_str.strip() == ""):
                    raise BusinessRuleValidationException(f"Custom field '{defn.field_name}' is required.")

                if val_str is not None and val_str.strip() != "":
                    if defn.field_type == "number":
                        try:
                            float(val_str)
                        except ValueError:
                            raise BusinessRuleValidationException(f"Custom field '{defn.field_name}' value must be a number.")
                    elif defn.field_type == "date":
                        try:
                            date.fromisoformat(val_str)
                        except ValueError:
                            raise BusinessRuleValidationException(f"Custom field '{defn.field_name}' value must be a valid date (YYYY-MM-DD).")
                    elif defn.field_type == "dropdown":
                        opts = defn.dropdown_options or []
                        if isinstance(opts, dict):
                            opts = opts.get("options", [])
                        if val_str not in opts:
                            raise BusinessRuleValidationException(f"Custom field '{defn.field_name}' value must be one of {opts}.")

        def repo_tx():
            with SessionLocal() as db:
                rec = db.query(HRCustomFieldValue).filter(
                    HRCustomFieldValue.organization_id == organization_id,
                    HRCustomFieldValue.definition_id == definition_id,
                    HRCustomFieldValue.record_id == record_id,
                    HRCustomFieldValue.is_deleted == False
                ).first()

                if not rec:
                    rec = HRCustomFieldValue(
                        organization_id=organization_id,
                        definition_id=definition_id,
                        record_id=record_id,
                        field_value=val_str
                    )
                    db.add(rec)
                else:
                    rec.field_value = val_str
                    rec.touch(updated_by=actor_id)
                    db.add(rec)
                db.commit()
                fresh = db.query(HRCustomFieldValue).filter(HRCustomFieldValue.id == rec.id).first()
                return self._to_dict(fresh)

        db = SessionLocal()
        actor = db.query(Employee).filter(Employee.id == actor_id).first()
        if not actor:
            raise ValueError("Actor not found")

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=lambda: None,
            permission_name="employee:create",
            entitlement_name="self_service_admin",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="SET_CUSTOM_FIELD_VALUE",
            audit_entity_name="HRCustomFieldValue",
            domain_event_fn=lambda result: None,
            notification_title="Custom Field Value Updated",
            notification_message_fn=lambda result: f"Custom field value set successfully.",
            notification_employee_id_fn=lambda result: record_id
        )


class HRApprovalChainDefinitionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRApprovalChainDefinition, "HRApprovalChainDefinition", "self_service_admin", "self_service_admin")


class HRIntegrationConfigServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRIntegrationConfig, "HRIntegrationConfig", "self_service_admin", "self_service_admin")


class HRRoleServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Role, "Role", "self_service_admin", "self_service_admin")

    def assign_permissions_to_role(self, organization_id: UUID, role_id: UUID, permission_ids: List[UUID], actor_id: UUID) -> Dict[str, Any]:
        with SessionLocal() as db:
            from app.database.models.auth import role_permissions, Permission
            role = db.query(Role).filter(
                Role.organization_id == organization_id,
                Role.id == role_id,
                Role.is_deleted == False
            ).first()
            if not role:
                raise BusinessRuleValidationException("Role not found.")

            curr_perms = db.query(Permission.name).join(role_permissions).filter(
                role_permissions.c.role_id == role_id,
                role_permissions.c.organization_id == organization_id
            ).all()
            before_state = [p[0] for p in curr_perms]

            db.execute(role_permissions.delete().where(
                role_permissions.c.role_id == role_id,
                role_permissions.c.organization_id == organization_id
            ))

            for perm_id in permission_ids:
                db.execute(role_permissions.insert().values(
                    role_id=role_id,
                    permission_id=perm_id,
                    organization_id=organization_id
                ))
            
            new_perms = db.query(Permission.name).join(role_permissions).filter(
                role_permissions.c.role_id == role_id,
                role_permissions.c.organization_id == organization_id
            ).all()
            after_state = [p[0] for p in new_perms]

            create_audit_entry(
                db=db,
                organization_id=organization_id,
                actor_id=actor_id,
                action="ASSIGN_ROLE_PERMISSIONS",
                entity_name="Role",
                entity_id=role_id,
                new_values={"before_permissions": before_state, "after_permissions": after_state}
            )
            db.commit()

            return {
                "role_id": str(role_id),
                "permissions": after_state
            }


class HRPermissionServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(Permission, "Permission", "self_service_admin", "self_service_admin")


class HRSalaryAdvanceRequestServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRSalaryAdvanceRequest, "HRSalaryAdvanceRequest", "scale_features", "payroll")


class HREarnedWageAccessRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HREarnedWageAccessRecord, "HREarnedWageAccessRecord", "scale_features", "payroll")


class HREmployeeLoanServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HREmployeeLoan, "HREmployeeLoan", "scale_features", "payroll")


class HRWorkforceTransferServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRWorkforceTransfer, "HRWorkforceTransfer", "scale_features", "employee")

    def transfer_single(self, organization_id: UUID, employee_id: UUID, to_legal_entity_id: UUID, transfer_date: date, transfer_type: str, actor_id: UUID) -> Dict[str, Any]:
        def input_val():
            pass
        def business_val():
            pass
        db = SessionLocal()
        def repo_tx():
            emp = db.query(Employee).filter(Employee.id == employee_id, Employee.is_deleted == False).first()
            if not emp:
                raise ValueError("Employee not found")
            from_entity_id = emp.legal_entity_id
            
            # Record transfer
            tf = HRWorkforceTransfer(
                organization_id=organization_id,
                employee_id=employee_id,
                from_legal_entity_id=from_entity_id,
                to_legal_entity_id=to_legal_entity_id,
                transfer_date=transfer_date,
                transfer_type=transfer_type,
                status="Completed"
            )
            # Update employee legal entity
            emp.legal_entity_id = to_legal_entity_id
            db.add(tf)
            db.add(emp)
            db.flush()
            return tf

        actor = db.query(Employee).filter(Employee.id == actor_id).first()
        if not actor:
            raise ValueError("Actor not found")

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=lambda: None,
            permission_name="employee:create",
            entitlement_name="scale_features",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="WORKFORCE_TRANSFER",
            audit_entity_name="HRWorkforceTransfer",
            domain_event_fn=lambda r: None,
            notification_title="Workforce Transfer Processed",
            notification_message_fn=lambda r: f"Workforce transfer processed for employee.",
            notification_employee_id_fn=lambda r: employee_id
        )

    def bulk_transfer(self, organization_id: UUID, payload: Dict[str, Any], actor_id: UUID) -> List[Dict[str, Any]]:
        employee_ids = [UUID(eid) for eid in payload.get("employee_ids", [])]
        to_legal_entity_id = UUID(payload["to_legal_entity_id"])
        transfer_date = date.fromisoformat(payload["transfer_date"])
        transfer_type = payload.get("transfer_type", "Bulk Transfer")

        results = []
        for emp_id in employee_ids:
            res = self.transfer_single(organization_id, emp_id, to_legal_entity_id, transfer_date, transfer_type, actor_id)
            results.append(res)
        return results


class HROrgUnitChangeServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HROrgUnitChange, "HROrgUnitChange", "scale_features", "employee")


class HRAlumniRecordServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRAlumniRecord, "HRAlumniRecord", "scale_features", "recruiting")

    def rehire_check(self, organization_id: UUID, email: str) -> Dict[str, Any]:
        with SessionLocal() as db:
            alumni = db.query(HRAlumniRecord).join(Employee, HRAlumniRecord.former_employee_reference == Employee.id).filter(
                HRAlumniRecord.organization_id == organization_id,
                Employee.email == email,
                HRAlumniRecord.is_deleted == False
            ).first()
            if alumni:
                return {
                    "exists": True,
                    "rehire_eligible": alumni.rehire_eligible,
                    "departure_date": alumni.departure_date.isoformat(),
                    "last_role": alumni.last_role
                }
            return {"exists": False}


class HRInternalOpportunityServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRInternalOpportunity, "HRInternalOpportunity", "scale_features", "recruiting")


class HRMarketplaceMatchServiceStub(BaseServiceStub):
    def __init__(self):
        super().__init__(HRMarketplaceMatch, "HRMarketplaceMatch", "scale_features", "recruiting")

    def get_matches_for_employee(self, organization_id: UUID, employee_id: UUID) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            from app.database.models.scale_features import HRInternalOpportunity, HRMarketplaceMatch
            from app.database.models.talent_lifecycle_compliance import HREmployeeSkill, HRSkill
            
            # Load employee skills
            emp_skills = [s.skill.skill_name for s in db.query(HREmployeeSkill).join(HRSkill).filter(
                HREmployeeSkill.employee_id == employee_id,
                HREmployeeSkill.organization_id == organization_id,
                HREmployeeSkill.is_deleted == False
            ).all()]
            
            # Load open opportunities
            opps = db.query(HRInternalOpportunity).filter(
                HRInternalOpportunity.organization_id == organization_id,
                HRInternalOpportunity.status == "Open",
                HRInternalOpportunity.is_deleted == False
            ).all()
            
            matches = []
            for opp in opps:
                req_skills = opp.required_skills or []
                if req_skills:
                    overlap = set(emp_skills).intersection(set(req_skills))
                    score = float(len(overlap)) / float(len(req_skills))
                else:
                    score = 0.0
                    
                # Check if match record exists
                match = db.query(HRMarketplaceMatch).filter(
                    HRMarketplaceMatch.opportunity_id == opp.id,
                    HRMarketplaceMatch.employee_id == employee_id,
                    HRMarketplaceMatch.organization_id == organization_id,
                    HRMarketplaceMatch.is_deleted == False
                ).first()
                
                if not match:
                    match = HRMarketplaceMatch(
                        organization_id=organization_id,
                        opportunity_id=opp.id,
                        employee_id=employee_id,
                        match_score=score,
                        employee_expressed_interest=False
                    )
                    db.add(match)
                else:
                    match.match_score = score
                    db.add(match)
                    
                db.flush()
                matches.append(self._to_dict(match))
                
            db.commit()
            matches.sort(key=lambda m: m["match_score"], reverse=True)
            return matches


hr_custom_field_definition_service = HRCustomFieldDefinitionServiceStub()
hr_custom_field_value_service = HRCustomFieldValueServiceStub()
hr_approval_chain_definition_service = HRApprovalChainDefinitionServiceStub()
hr_integration_config_service = HRIntegrationConfigServiceStub()
hr_role_service = HRRoleServiceStub()
hr_permission_service = HRPermissionServiceStub()

hr_salary_advance_request_service = HRSalaryAdvanceRequestServiceStub()
hr_earned_wage_access_record_service = HREarnedWageAccessRecordServiceStub()
hr_employee_loan_service = HREmployeeLoanServiceStub()
hr_workforce_transfer_service = HRWorkforceTransferServiceStub()
hr_org_unit_change_service = HROrgUnitChangeServiceStub()
hr_alumni_record_service = HRAlumniRecordServiceStub()
hr_internal_opportunity_service = HRInternalOpportunityServiceStub()
hr_marketplace_match_service = HRMarketplaceMatchServiceStub()


