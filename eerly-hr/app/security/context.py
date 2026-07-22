import contextvars
import sqlalchemy as sa
from typing import Optional, Any
from uuid import UUID
from app.database.models.auth import Employee
from app.database.models.hr import Department

# Context Var to store current request's authenticated Employee
current_user_ctx: contextvars.ContextVar[Optional[Employee]] = contextvars.ContextVar("current_user", default=None)

def apply_employee_security_filter(query, model_class: Any, current_user: Optional[Employee] = None):
    """Applies within-organization, employee-level record security filters:
    - Admin (with employee:view_all permission) can access all records within their organization.
    - Managers (with employee:view_reports permission) can access own and direct reports' records.
    - Regular Employees can only access their own records.
    """
    if current_user is None:
        current_user = current_user_ctx.get()
        
    if not current_user:
        return query

    db = query.session
    from app.security.audit.service import ZERO_ACTOR_ID
    if current_user.id != ZERO_ACTOR_ID:
        from sqlalchemy.orm import joinedload
        from app.database.models.auth import Role
        current_user = db.query(Employee).options(joinedload(Employee.roles).joinedload(Role.permissions)).filter(
            Employee.id == current_user.id,
            Employee.is_deleted == False
        ).first()
        if not current_user:
            return query
        print(f"[CONTEXT SECURITY FILTER] Model: {model_class.__name__}, User: {current_user.email}, Roles: {[r.name for r in current_user.roles]}")
        
        # Enforce multi-tenant isolation: restrict queries to current user's organization
        if hasattr(model_class, "organization_id") and current_user.organization_id:
            query = query.filter(model_class.organization_id == current_user.organization_id)

    # System actor (ZERO_ACTOR_ID) or Admin with global view permission bypasses filter
    from app.security.audit.service import ZERO_ACTOR_ID
    if current_user.id == ZERO_ACTOR_ID:
        return query

    # Document-specific confidentiality filters
    from app.database.models.document import HRDocument, HRDocumentVersion
    if model_class == HRDocument:
        if any(role.name == "Administrator" for role in current_user.roles):
            return query
        if any(role.name == "Manager" for role in current_user.roles):
            return query.filter(
                sa.or_(
                    HRDocument.confidentiality_tier.in_(["Public", "Internal"]),
                    HRDocument.employee_id == current_user.id
                )
            )
        return query.filter(
            sa.or_(
                HRDocument.confidentiality_tier == "Public",
                HRDocument.employee_id == current_user.id
            )
        )

    if model_class == HRDocumentVersion:
        if any(role.name == "Administrator" for role in current_user.roles):
            return query
        query = query.join(HRDocument, HRDocumentVersion.document_id == HRDocument.id)
        if any(role.name == "Manager" for role in current_user.roles):
            return query.filter(
                sa.or_(
                    HRDocument.confidentiality_tier.in_(["Public", "Internal"]),
                    HRDocument.employee_id == current_user.id
                )
            )
        return query.filter(
            sa.or_(
                HRDocument.confidentiality_tier == "Public",
                HRDocument.employee_id == current_user.id
            )
        )

    # Payroll specific restricted confidentiality
    from app.database.models.payroll import HRSalaryStructure, HRPayslip, HRCompensationRevision, HRGarnishment
    if model_class in [HRSalaryStructure, HRPayslip, HRCompensationRevision, HRGarnishment]:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(model_class.employee_id == current_user.id)

    # Recruiting / ATS specific restricted confidentiality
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
    if model_class == HRJobRequisition:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        return query.filter(HRJobRequisition.requested_by == current_user.id)

    if model_class == HRCandidate:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        db = query.session
        interviewer_candidate_ids = db.query(HRInterview.candidate_id).filter(
            HRInterview.interviewer_employee_id == current_user.id,
            HRInterview.is_deleted == False
        ).scalar_subquery()
        return query.filter(
            sa.or_(
                HRCandidate.referrer_id == current_user.id,
                HRCandidate.id.in_(interviewer_candidate_ids)
            )
        )

    if model_class == HRInterview:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        return query.filter(HRInterview.interviewer_employee_id == current_user.id)

    if model_class == HRInterviewScorecard:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        db = query.session
        decision_stages = db.query(HRPipelineStage.id).filter(
            HRPipelineStage.stage_name.in_(["Offer", "Hired", "Rejected"]),
            HRPipelineStage.is_deleted == False
        ).scalar_subquery()
        decision_candidate_ids = db.query(HRCandidate.id).filter(
            HRCandidate.current_stage_id.in_(decision_stages),
            HRCandidate.is_deleted == False
        ).scalar_subquery()
        decision_interview_ids = db.query(HRInterview.id).filter(
            HRInterview.candidate_id.in_(decision_candidate_ids),
            HRInterview.is_deleted == False
        ).scalar_subquery()
        return query.filter(
            sa.or_(
                HRInterviewScorecard.interviewer_employee_id == current_user.id,
                HRInterviewScorecard.interview_id.in_(decision_interview_ids)
            )
        )

    if model_class == HROffer:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        return query.filter(sa.false())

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

    if model_class in [HROnboardingTemplate, HROnboardingTemplateTask, HROffboardingTemplate, HROffboardingTemplateTask]:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        return query.filter(sa.false())

    if model_class == HROnboardingInstance:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        return query.filter(
            sa.or_(
                HROnboardingInstance.employee_id == current_user.id,
                HROnboardingInstance.buddy_employee_id == current_user.id
            )
        )

    if model_class == HROnboardingInstanceTask:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        query = query.join(HROnboardingInstance, HROnboardingInstanceTask.instance_id == HROnboardingInstance.id)
        return query.filter(
            sa.or_(
                HROnboardingInstance.employee_id == current_user.id,
                HROnboardingInstance.buddy_employee_id == current_user.id
            )
        )

    if model_class == HROffboardingInstance:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        return query.filter(sa.false())

    if model_class == HROffboardingInstanceTask:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        return query.filter(sa.false())

    if model_class == HRExitInterview:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRExitInterview.conducted_by_employee_id == current_user.id)

    from app.database.models.talent import (
        HRReviewCycle,
        HRGoal,
        HRFeedbackEntry,
        HRReviewInstance,
        HRReviewResponse,
        HRCalibrationAdjustment,
        HRPIP,
        HRPIPCheckin,
    )

    if model_class == HRFeedbackEntry:
        # Admins/HR can see all
        if current_user.has_permission("employee:view_all"):
            return query
        db = query.session
        # Subject's direct manager subquery
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            Employee.department_id.in_(managed_dept_subquery),
            Employee.is_deleted == False
        ).scalar_subquery()
        
        return query.filter(
            sa.or_(
                # 1. Author can always see
                HRFeedbackEntry.author_employee_id == current_user.id,
                # 2. Subject can see if scope is Public or Subject+Manager
                sa.and_(
                    HRFeedbackEntry.employee_id == current_user.id,
                    HRFeedbackEntry.visibility_scope.in_(["Public", "Subject+Manager"])
                ),
                # 3. Manager can see if scope is Public, Subject+Manager, or ManagerOnly
                sa.and_(
                    HRFeedbackEntry.employee_id.in_(allowed_emp_subquery),
                    HRFeedbackEntry.visibility_scope.in_(["Public", "Subject+Manager", "ManagerOnly"])
                )
            )
        )

    if model_class == HRReviewResponse:
        db = query.session
        # Get finalized instance IDs
        finalized_instance_subquery = db.query(HRReviewInstance.id).filter(
            HRReviewInstance.status == "Finalized",
            HRReviewInstance.is_deleted == False
        ).scalar_subquery()

        if current_user.has_permission("employee:view_all"):
            return query.filter(
                sa.or_(
                    HRReviewResponse.review_instance_id.in_(finalized_instance_subquery),
                    HRReviewResponse.reviewer_employee_id == current_user.id
                )
            )
            
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            sa.or_(
                Employee.id == current_user.id,
                Employee.department_id.in_(managed_dept_subquery)
            ),
            Employee.is_deleted == False
        ).scalar_subquery()
        
        # Finalized instances for allowed employees
        allowed_finalized_instance_subquery = db.query(HRReviewInstance.id).filter(
            HRReviewInstance.status == "Finalized",
            HRReviewInstance.employee_id.in_(allowed_emp_subquery),
            HRReviewInstance.is_deleted == False
        ).scalar_subquery()

        return query.filter(
            sa.or_(
                # Own response (even if draft/pending)
                HRReviewResponse.reviewer_employee_id == current_user.id,
                # Finalized response for employee / report
                HRReviewResponse.review_instance_id.in_(allowed_finalized_instance_subquery)
            )
        )

    if model_class == HRCalibrationAdjustment:
        # Admins/HR can see all
        if current_user.has_permission("employee:view_all"):
            return query
        db = query.session
        # Direct manager of the employee can see calibration adjustments
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            Employee.department_id.in_(managed_dept_subquery),
            Employee.is_deleted == False
        ).scalar_subquery()
        
        # Instance IDs for reports
        report_instances_subquery = db.query(HRReviewInstance.id).filter(
            HRReviewInstance.employee_id.in_(allowed_emp_subquery),
            HRReviewInstance.is_deleted == False
        ).scalar_subquery()

        return query.filter(
            HRCalibrationAdjustment.review_instance_id.in_(report_instances_subquery)
        )

    if model_class == HRPIPCheckin:
        # Join HRPIP and apply PIP filter
        if current_user.has_permission("employee:view_all"):
            return query
        db = query.session
        
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            sa.or_(
                Employee.id == current_user.id,
                Employee.department_id.in_(managed_dept_subquery)
            ),
            Employee.is_deleted == False
        ).scalar_subquery()
        
        # PIPs for allowed employees
        allowed_pips_subquery = db.query(HRPIP.id).filter(
            HRPIP.employee_id.in_(allowed_emp_subquery),
            HRPIP.is_deleted == False
        ).scalar_subquery()
        
        return query.filter(
            HRPIPCheckin.pip_id.in_(allowed_pips_subquery)
        )

    # Health & Safety module specific access controls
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

    if model_class == HRSafetyIncident:
        is_hs_officer = any(role.name == "Health & Safety Officer" for role in current_user.roles)
        if is_hs_officer:
            return query
        
        # Managers can see reports of employees they manage
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            Employee.department_id.in_(managed_dept_subquery),
            Employee.is_deleted == False
        ).scalar_subquery()
        
        return query.filter(
            sa.or_(
                HRSafetyIncident.reported_by == current_user.id,
                HRSafetyIncident.reported_by.in_(allowed_emp_subquery)
            )
        )

    if model_class in [HROccupationalHealthCase, HRRehabCase, HRFitnessForDutyCertification, HRWorkersCompClaim, HREAPReferral]:
        is_hs_officer = any(role.name == "Health & Safety Officer" for role in current_user.roles)
        if is_hs_officer:
            return query
        return query.filter(model_class.employee_id == current_user.id)

    if model_class == HRReturnToWorkPlan:
        is_hs_officer = any(role.name == "Health & Safety Officer" for role in current_user.roles)
        if is_hs_officer:
            return query
        return query.join(HRRehabCase, HRReturnToWorkPlan.rehab_case_id == HRRehabCase.id).filter(
            HRRehabCase.employee_id == current_user.id
        )

    if model_class in [HRAccommodationRequest, HRErgonomicAssessmentRequest]:
        is_hs_officer = any(role.name == "Health & Safety Officer" for role in current_user.roles)
        if is_hs_officer:
            return query
        
        # Managers can see reports of employees they manage
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            Employee.department_id.in_(managed_dept_subquery),
            Employee.is_deleted == False
        ).scalar_subquery()
        
        return query.filter(
            sa.or_(
                model_class.employee_id == current_user.id,
                model_class.employee_id.in_(allowed_emp_subquery)
            )
        )

    # Employee Relations and Compliance filters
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

    if model_class == HRGrievance:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        if is_ethics_officer:
            return query
        return query.filter(HRGrievance.filed_by == current_user.id)

    if model_class == HRERCase:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        if is_ethics_officer:
            return query
        return query.filter(HRERCase.assigned_investigator_id == current_user.id)

    if model_class == HRInvestigationRecord:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        if is_ethics_officer:
            return query
        query = query.join(HRERCase, HRInvestigationRecord.case_id == HRERCase.id)
        return query.filter(HRERCase.assigned_investigator_id == current_user.id)

    if model_class == HRDisciplinaryAction:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        if is_ethics_officer:
            return query
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            Employee.department_id.in_(managed_dept_subquery),
            Employee.is_deleted == False
        ).scalar_subquery()
        return query.filter(
            sa.or_(
                HRDisciplinaryAction.employee_id == current_user.id,
                HRDisciplinaryAction.employee_id.in_(allowed_emp_subquery)
            )
        )

    if model_class == HRUnionRelationsRecord:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_ethics_officer or is_admin:
            return query
        return query.filter(sa.false())

    if model_class == HRWhistleblowerReport:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        if is_ethics_officer:
            return query
        return query.filter(
            sa.or_(
                HRWhistleblowerReport.filer_employee_id == current_user.id,
                HRWhistleblowerReport.handled_by == current_user.id
            )
        )

    if model_class in [HRComplianceObligation, HRComplianceCompletion]:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_manager = any(role.name == "Manager" for role in current_user.roles)
        if is_admin or is_manager:
            return query
        return query.filter(sa.false())

    if model_class == HREEOPrivacyRequest:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_manager = any(role.name == "Manager" for role in current_user.roles)
        if is_admin or is_manager:
            return query
        return query.filter(sa.false())

    if model_class == HRWorkAuthorizationRecord:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRWorkAuthorizationRecord.employee_id == current_user.id)

    # Final module extensions filters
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

    if model_class == HRSurveyDefinition:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(sa.false())

    if model_class == HRSurveyResponse:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRSurveyResponse.employee_id == current_user.id)

    if model_class == HRHelpdeskTicket:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRHelpdeskTicket.employee_id == current_user.id)

    if model_class == HRVisaRecord:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRVisaRecord.employee_id == current_user.id)

    if model_class == HRRelocationRequest:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRRelocationRequest.employee_id == current_user.id)

    if model_class == HRBenefitPlan:
        return query

    if model_class == HRBenefitEnrollment:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRBenefitEnrollment.employee_id == current_user.id)

    if model_class == HRContingentWorker:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRContingentWorker.converted_employee_id == current_user.id)

    if model_class == HRStatementOfWork:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        query = query.join(HRContingentWorker, HRStatementOfWork.contingent_worker_id == HRContingentWorker.id)
        return query.filter(HRContingentWorker.converted_employee_id == current_user.id)

    if model_class == HRFleetVehicle:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(HRFleetVehicle.assigned_employee_id == current_user.id)

    if model_class == HRFleetMaintenanceRecord:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(sa.false())

    # Compliance Pack & Statutory ID filters
    from app.database.models.compliance_pack import (
        HRLegalEntity,
        HREmployeeStatutoryID,
        HRCompliancePack,
        HRPackStatutoryRule,
        HRPackLeaveType,
        HRPackFilingTemplate,
    )

    if model_class == HREmployeeStatutoryID:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        if is_ethics_officer:
            return query
        return query.filter(HREmployeeStatutoryID.employee_id == current_user.id)

    if model_class in [HRLegalEntity, HRCompliancePack, HRPackStatutoryRule, HRPackLeaveType, HRPackFilingTemplate]:
        return query

    # Talent lifecycle & compliance filters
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

    if model_class in [HRPoshCommitteeMember, HRJobGrade, HRJobFamily, HRSkill, HRDesignationSkill, HREmployeeSkill]:
        return query

    if model_class == HRPoshComplaint:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_ethics_officer or is_admin:
            return query
        
        # Check if user is assigned committee member or filed it
        db = query.session
        assigned_complaint_subquery = db.query(HRPoshComplaintCommitteeMember.complaint_id).filter(
            HRPoshComplaintCommitteeMember.employee_id == current_user.id,
            HRPoshComplaintCommitteeMember.is_deleted == False
        ).scalar_subquery()
        
        return query.filter(
            sa.or_(
                HRPoshComplaint.filed_by == current_user.id,
                HRPoshComplaint.id.in_(assigned_complaint_subquery)
            )
        )

    if model_class == HRPoshComplaintCommitteeMember:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_ethics_officer or is_admin:
            return query
            
        db = query.session
        assigned_complaint_subquery = db.query(HRPoshComplaintCommitteeMember.complaint_id).filter(
            HRPoshComplaintCommitteeMember.employee_id == current_user.id,
            HRPoshComplaintCommitteeMember.is_deleted == False
        ).scalar_subquery()
        
        filed_complaint_subquery = db.query(HRPoshComplaint.id).filter(
            HRPoshComplaint.filed_by == current_user.id,
            HRPoshComplaint.is_deleted == False
        ).scalar_subquery()
        
        return query.filter(
            sa.or_(
                HRPoshComplaintCommitteeMember.complaint_id.in_(assigned_complaint_subquery),
                HRPoshComplaintCommitteeMember.complaint_id.in_(filed_complaint_subquery)
            )
        )

    if model_class in [HRPoshAnnualTraining, HRContractLabourEngagement, HRDpdpBreachLog]:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_ethics_officer or is_admin:
            return query
        return query.filter(sa.false())

    if model_class == HRDpdpConsentRecord:
        is_ethics_officer = any(role.name == "Ethics/Compliance Officer" for role in current_user.roles)
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_ethics_officer or is_admin:
            return query
        return query.filter(HRDpdpConsentRecord.employee_id == current_user.id)

    if model_class == HRBackgroundVerificationCheck:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        is_recruiter = any(role.name == "Recruiter" for role in current_user.roles)
        if is_admin or is_recruiter:
            return query
        return query.filter(HRBackgroundVerificationCheck.employee_id == current_user.id)



    # LOA Case Management filters
    from app.database.models.loa import HRLoaCase, HRLoaDocumentation, HRLoaExtension

    if model_class in [HRLoaCase, HRLoaExtension]:
        is_privileged = any(role.name in ["Health & Safety Officer", "Administrator", "Ethics/Compliance Officer"] for role in current_user.roles)
        if is_privileged:
            return query
        
        db = query.session
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            Employee.department_id.in_(managed_dept_subquery),
            Employee.is_deleted == False
        ).scalar_subquery()
        
        if model_class == HRLoaCase:
            return query.filter(
                sa.or_(
                    HRLoaCase.employee_id == current_user.id,
                    HRLoaCase.employee_id.in_(allowed_emp_subquery)
                )
            )
        else: # HRLoaExtension
            query = query.join(HRLoaCase, HRLoaExtension.loa_case_id == HRLoaCase.id)
            return query.filter(
                sa.or_(
                    HRLoaCase.employee_id == current_user.id,
                    HRLoaCase.employee_id.in_(allowed_emp_subquery)
                )
            )

    if model_class == HRLoaDocumentation:
        is_privileged = any(role.name in ["Health & Safety Officer", "Administrator", "Ethics/Compliance Officer"] for role in current_user.roles)
        if is_privileged:
            return query
        
        query = query.join(HRLoaCase, HRLoaDocumentation.loa_case_id == HRLoaCase.id)
        return query.filter(HRLoaCase.employee_id == current_user.id)

    from app.database.models.admin_config import (
        HRCustomFieldDefinition,
        HRCustomFieldValue,
        HRApprovalChainDefinition,
        HRIntegrationConfig,
    )
    if model_class == HRCustomFieldDefinition:
        return query.filter(HRCustomFieldDefinition.organization_id == current_user.organization_id)

    if model_class == HRCustomFieldValue:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        db = query.session
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        allowed_emp_subquery = db.query(Employee.id).filter(
            sa.or_(
                Employee.id == current_user.id,
                Employee.department_id.in_(managed_dept_subquery)
            ),
            Employee.is_deleted == False
        ).scalar_subquery()
        return query.filter(HRCustomFieldValue.record_id.in_(allowed_emp_subquery))

    if model_class == HRApprovalChainDefinition:
        return query.filter(HRApprovalChainDefinition.organization_id == current_user.organization_id)

    if model_class == HRIntegrationConfig:
        is_admin = any(role.name == "Administrator" for role in current_user.roles)
        if is_admin:
            return query
        return query.filter(sa.false())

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

    if model_class in [HRSalaryAdvanceRequest, HREarnedWageAccessRecord, HREmployeeLoan]:
        is_privileged = any(role.name == "Administrator" for role in current_user.roles) or current_user.has_permission("payroll:read")
        if is_privileged:
            return query
        return query.filter(model_class.employee_id == current_user.id)

    from app.database.models.loa import HRLoaCase, HRLoaExtension, HRLoaDocumentation
    if model_class in [HRLoaCase, HRLoaExtension, HRLoaDocumentation]:
        is_privileged = (
            any(role.name in ["Administrator", "Health & Safety Officer", "Ethics/Compliance Officer"] for role in current_user.roles) or
            current_user.has_permission("health_safety:case_read") or
            current_user.has_permission("employee_relations:read")
        )
        if is_privileged:
            return query

    if model_class == HRWorkforceTransfer:
        is_privileged = any(role.name == "Administrator" for role in current_user.roles) or current_user.has_permission("employee:create")
        if is_privileged:
            return query
        return query.filter(HRWorkforceTransfer.employee_id == current_user.id)

    if model_class == HROrgUnitChange:
        return query.filter(HROrgUnitChange.organization_id == current_user.organization_id)

    if model_class == HRAlumniRecord:
        is_privileged = any(role.name in ["Administrator", "Recruiter"] for role in current_user.roles) or current_user.has_permission("recruiting:read")
        if is_privileged:
            return query
        return query.filter(HRAlumniRecord.former_employee_reference == current_user.id)

    if model_class == HRInternalOpportunity:
        return query.filter(HRInternalOpportunity.organization_id == current_user.organization_id)

    if model_class == HRMarketplaceMatch:
        is_privileged = any(role.name == "Administrator" for role in current_user.roles) or current_user.has_permission("employee:create")
        if is_privileged:
            return query
        return query.filter(HRMarketplaceMatch.employee_id == current_user.id)

    # Position Management & Compensation Planning RLS
    from app.database.models.position import HRPosition, HRPositionAssignment
    from app.database.models.compensation_planning import HRCompCycle, HRCompBudgetPool, HRMeritRecommendation

    if model_class in [HRPosition, HRPositionAssignment]:
        return query

    if model_class in [HRCompCycle, HRCompBudgetPool]:
        is_admin = any(role.name in ["Administrator", "HR", "Finance"] for role in current_user.roles) or current_user.has_permission("payroll:approve")
        is_manager = any(role.name == "Manager" for role in current_user.roles) or current_user.has_permission("employee:view_reports")
        if is_admin or is_manager:
            return query
        return query.filter(sa.false())

    if model_class == HRMeritRecommendation:
        is_admin = any(role.name in ["Administrator", "HR", "Finance"] for role in current_user.roles) or current_user.has_permission("payroll:approve")
        if is_admin:
            return query
        if current_user.has_permission("employee:view_reports"):
            return query.filter(HRMeritRecommendation.manager_id == current_user.id)
        return query.filter(sa.false())



    filter_col = None
    from app.database.models.expense import HRExpenseLineItem, HRExpensePolicyFlag, HRExpenseClaim
    if model_class == HRExpenseLineItem:
        if current_user.has_permission("employee:view_all"):
            return query
        query = query.join(HRExpenseClaim, HRExpenseLineItem.claim_id == HRExpenseClaim.id)
        filter_col = HRExpenseClaim.employee_id
    elif model_class == HRExpensePolicyFlag:
        if current_user.has_permission("employee:view_all"):
            return query
        query = query.join(HRExpenseClaim, HRExpensePolicyFlag.claim_id == HRExpenseClaim.id)
        filter_col = HRExpenseClaim.employee_id

    from app.database.models.compensation_planning import HRMeritRecommendation
    if model_class == HRMeritRecommendation:
        is_admin = any(role.name in ["Administrator", "HR", "Finance"] for role in current_user.roles) or current_user.has_permission("payroll:write")
        if is_admin:
            return query
        if current_user.has_permission("employee:view_reports"):
            return query.filter(HRMeritRecommendation.manager_id == current_user.id)
        return query.filter(sa.false())

    from app.database.models.succession import HRSuccessionPool, HRSuccessorCandidate, HRSuccessionReview
    from app.database.models.position import HRPosition
    if model_class in [HRSuccessionPool, HRSuccessorCandidate, HRSuccessionReview]:
        is_admin = any(role.name in ["Administrator", "HR", "Finance"] for role in current_user.roles) or current_user.has_permission("employee:view_all")
        if is_admin:
            return query
        if current_user.has_permission("employee:view_reports"):
            db = query.session
            managed_dept_subquery = db.query(Department.id).filter(
                Department.manager_id == current_user.id,
                Department.is_deleted == False
            ).scalar_subquery()
            managed_pos_subquery = db.query(HRPosition.id).filter(
                HRPosition.department_id.in_(managed_dept_subquery),
                HRPosition.is_deleted == False
            ).scalar_subquery()

            if model_class == HRSuccessionPool:
                return query.filter(HRSuccessionPool.position_id.in_(managed_pos_subquery))
            elif model_class == HRSuccessorCandidate:
                pool_subquery = db.query(HRSuccessionPool.id).filter(
                    HRSuccessionPool.position_id.in_(managed_pos_subquery),
                    HRSuccessionPool.is_deleted == False
                ).scalar_subquery()
                return query.filter(HRSuccessorCandidate.pool_id.in_(pool_subquery))
            elif model_class == HRSuccessionReview:
                pool_subquery = db.query(HRSuccessionPool.id).filter(
                    HRSuccessionPool.position_id.in_(managed_pos_subquery),
                    HRSuccessionPool.is_deleted == False
                ).scalar_subquery()
                return query.filter(HRSuccessionReview.pool_id.in_(pool_subquery))

        return query.filter(sa.false())

    from app.database.models.lms import HRCourse, HRCourseEnrollment, HRCertification, HREmployeeCertification
    from app.database.models.analytics_engagement_extensions import HRBenefitLifeEvent
    if model_class in [HRCourse, HRCertification]:
        return query

    if model_class in [HRCourseEnrollment, HREmployeeCertification, HRBenefitLifeEvent]:
        is_admin = any(role.name in ["Administrator", "HR"] for role in current_user.roles) or current_user.has_permission("employee:view_all")
        if is_admin:
            return query
        if current_user.has_permission("employee:view_reports"):
            db = query.session
            managed_dept_subquery = db.query(Department.id).filter(
                Department.manager_id == current_user.id,
                Department.is_deleted == False
            ).scalar_subquery()
            report_emp_subquery = db.query(Employee.id).filter(
                Employee.department_id.in_(managed_dept_subquery),
                Employee.is_deleted == False
            ).scalar_subquery()
            return query.filter(
                sa.or_(
                    model_class.employee_id == current_user.id,
                    model_class.employee_id.in_(report_emp_subquery)
                )
            )
        return query.filter(model_class.employee_id == current_user.id)

    if filter_col is not None:
        pass
    elif current_user.has_permission("employee:view_all"):
        return query

    # Find the column to filter on
    if filter_col is not None:
        pass
    elif model_class == Employee:
        filter_col = Employee.id
    elif hasattr(model_class, "employee_id"):
        filter_col = getattr(model_class, "employee_id")
    elif hasattr(model_class, "assigned_to"):
        filter_col = getattr(model_class, "assigned_to")
        
    if filter_col is None:
        return query

    db = query.session

    # Managers can view their own records and records of employees in departments they manage
    if current_user.has_permission("employee:view_reports"):
        managed_dept_subquery = db.query(Department.id).filter(
            Department.manager_id == current_user.id,
            Department.is_deleted == False
        ).scalar_subquery()
        
        allowed_emp_subquery = db.query(Employee.id).filter(
            sa.or_(
                Employee.id == current_user.id,
                Employee.department_id.in_(managed_dept_subquery)
            ),
            Employee.is_deleted == False
        ).scalar_subquery()
        
        return query.filter(filter_col.in_(allowed_emp_subquery))

    # Regular employees can only access their own records
    return query.filter(filter_col == current_user.id)
