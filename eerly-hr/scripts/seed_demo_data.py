import sys
import os
from datetime import date, datetime, timezone, timedelta

# Append workspace root to path so we can resolve app imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database.session.session import SessionLocal
from app.database.models.organization import Organization
from app.database.models.hr import Department, Leave, Designation
from app.database.models.auth import Employee, Role, Permission, employee_roles, role_permissions
from app.security.authentication.hash import hash_password

def seed_demo_data():
    db = SessionLocal()
    try:
        # 1. Reset-friendly / Idempotent cleanup: Delete Acme Corp, Globex Corp, and Eerly Org if they exist
        for org_name in ["Acme Corp", "Globex Corp", "Eerly Org"]:
            existing_org = db.query(Organization).filter(Organization.name == org_name).first()
            if existing_org:
                print(f"Found existing '{org_name}' demo data. Resetting/Deleting...")
                org_id = existing_org.id
                db.execute(employee_roles.delete().where(employee_roles.c.organization_id == org_id))
                db.execute(role_permissions.delete().where(role_permissions.c.organization_id == org_id))
                
                # Delete new recruiting records
                from app.database.models.recruiting import (
                    HROffer, HRInterviewScorecard, HRInterview,
                    HRCandidateStageHistory, HRCandidate,
                    HRPipelineStage, HRJobPosting, HRJobRequisition
                )
                db.query(HROffer).filter(HROffer.organization_id == org_id).delete()
                db.query(HRInterviewScorecard).filter(HRInterviewScorecard.organization_id == org_id).delete()
                db.query(HRInterview).filter(HRInterview.organization_id == org_id).delete()
                db.query(HRCandidateStageHistory).filter(HRCandidateStageHistory.organization_id == org_id).delete()
                db.query(HRCandidate).filter(HRCandidate.organization_id == org_id).delete()
                db.query(HRPipelineStage).filter(HRPipelineStage.organization_id == org_id).delete()
                db.query(HRJobPosting).filter(HRJobPosting.organization_id == org_id).delete()
                db.query(HRJobRequisition).filter(HRJobRequisition.organization_id == org_id).delete()

                # Delete onboarding/offboarding records
                from app.database.models.onboarding_offboarding import (
                    HRExitInterview, HROffboardingInstanceTask, HROffboardingInstance,
                    HROffboardingTemplateTask, HROffboardingTemplate, HROnboardingInstanceTask,
                    HROnboardingInstance, HROnboardingTemplateTask, HROnboardingTemplate
                )
                db.query(HRExitInterview).filter(HRExitInterview.organization_id == org_id).delete()
                db.query(HROffboardingInstanceTask).filter(HROffboardingInstanceTask.organization_id == org_id).delete()
                db.query(HROffboardingInstance).filter(HROffboardingInstance.organization_id == org_id).delete()
                db.query(HROffboardingTemplateTask).filter(HROffboardingTemplateTask.organization_id == org_id).delete()
                db.query(HROffboardingTemplate).filter(HROffboardingTemplate.organization_id == org_id).delete()
                db.query(HROnboardingInstanceTask).filter(HROnboardingInstanceTask.organization_id == org_id).delete()
                db.query(HROnboardingInstance).filter(HROnboardingInstance.organization_id == org_id).delete()
                db.query(HROnboardingTemplateTask).filter(HROnboardingTemplateTask.organization_id == org_id).delete()
                db.query(HROnboardingTemplate).filter(HROnboardingTemplate.organization_id == org_id).delete()

                # Delete performance, goals, and PIP records
                from app.database.models.talent import (
                    HRPIPCheckin, HRPIP, HRCalibrationAdjustment, HRReviewResponse,
                    HRReviewInstance, HRFeedbackEntry, HRGoal, HRReviewCycle, Performance
                )
                db.query(HRPIPCheckin).filter(HRPIPCheckin.organization_id == org_id).delete()
                db.query(HRPIP).filter(HRPIP.organization_id == org_id).delete()
                db.query(HRCalibrationAdjustment).filter(HRCalibrationAdjustment.organization_id == org_id).delete()
                db.query(HRReviewResponse).filter(HRReviewResponse.organization_id == org_id).delete()
                db.query(Performance).filter(Performance.organization_id == org_id).delete()
                db.query(HRReviewInstance).filter(HRReviewInstance.organization_id == org_id).delete()
                db.query(HRFeedbackEntry).filter(HRFeedbackEntry.organization_id == org_id).delete()
                db.query(HRGoal).filter(HRGoal.organization_id == org_id).delete()
                db.query(HRReviewCycle).filter(HRReviewCycle.organization_id == org_id).delete()

                # Delete new payroll records
                from app.database.models.payroll import (
                    HRPayslip, HRPayrollRun, HRCompensationRevision,
                    HRGarnishment, HRSalaryStructure, HRStatutoryRule, HRTaxSlab
                )
                db.query(HRPayslip).filter(HRPayslip.organization_id == org_id).delete()
                db.query(HRPayrollRun).filter(HRPayrollRun.organization_id == org_id).delete()
                db.query(HRCompensationRevision).filter(HRCompensationRevision.organization_id == org_id).delete()
                db.query(HRGarnishment).filter(HRGarnishment.organization_id == org_id).delete()
                db.query(HRSalaryStructure).filter(HRSalaryStructure.organization_id == org_id).delete()
                db.query(HRStatutoryRule).filter(HRStatutoryRule.organization_id == org_id).delete()
                db.query(HRTaxSlab).filter(HRTaxSlab.organization_id == org_id).delete()

                # Delete LOA tables
                from app.database.models.loa import HRLoaExtension, HRLoaDocumentation, HRLoaCase
                db.query(HRLoaExtension).filter(HRLoaExtension.organization_id == org_id).delete()
                db.query(HRLoaDocumentation).filter(HRLoaDocumentation.organization_id == org_id).delete()
                db.query(HRLoaCase).filter(HRLoaCase.organization_id == org_id).delete()

                # Delete compliance pack tables
                from app.database.models.compliance_pack import (
                    HRLegalEntity, HREmployeeStatutoryID, HRCompliancePack,
                    HRPackStatutoryRule, HRPackLeaveType, HRPackFilingTemplate
                )
                db.query(HREmployeeStatutoryID).filter(HREmployeeStatutoryID.organization_id == org_id).delete()
                db.query(HRPackStatutoryRule).filter(HRPackStatutoryRule.organization_id == org_id).delete()
                db.query(HRPackLeaveType).filter(HRPackLeaveType.organization_id == org_id).delete()
                db.query(HRPackFilingTemplate).filter(HRPackFilingTemplate.organization_id == org_id).delete()
                db.query(HRCompliancePack).filter(HRCompliancePack.organization_id == org_id).delete()
                db.query(HRLegalEntity).filter(HRLegalEntity.organization_id == org_id).delete()

                # Delete scale features
                from app.database.models.scale_features import (
                    HRSalaryAdvanceRequest, HREarnedWageAccessRecord, HREmployeeLoan,
                    HRWorkforceTransfer, HROrgUnitChange, HRAlumniRecord,
                    HRInternalOpportunity, HRMarketplaceMatch
                )
                db.query(HRSalaryAdvanceRequest).filter(HRSalaryAdvanceRequest.organization_id == org_id).delete()
                db.query(HREarnedWageAccessRecord).filter(HREarnedWageAccessRecord.organization_id == org_id).delete()
                db.query(HREmployeeLoan).filter(HREmployeeLoan.organization_id == org_id).delete()
                db.query(HRWorkforceTransfer).filter(HRWorkforceTransfer.organization_id == org_id).delete()
                db.query(HROrgUnitChange).filter(HROrgUnitChange.organization_id == org_id).delete()
                db.query(HRAlumniRecord).filter(HRAlumniRecord.organization_id == org_id).delete()
                db.query(HRInternalOpportunity).filter(HRInternalOpportunity.organization_id == org_id).delete()
                db.query(HRMarketplaceMatch).filter(HRMarketplaceMatch.organization_id == org_id).delete()

                db.query(Leave).filter(Leave.organization_id == org_id).delete()
                db.query(Employee).filter(Employee.organization_id == org_id).delete()
                db.query(Role).filter(Role.organization_id == org_id).delete()
                db.query(Permission).filter(Permission.organization_id == org_id).delete()
                db.query(Department).filter(Department.organization_id == org_id).delete()
                db.delete(existing_org)
                db.commit()
                print(f"Previous demo data for '{org_name}' cleaned up successfully.")

        # Seed System Organization to prevent FK violations on background task runs
        from uuid import UUID
        system_org_id = UUID("11111111-1111-1111-1111-111111111111")
        existing_sys = db.query(Organization).filter(Organization.id == system_org_id).first()
        if existing_sys:
            db.query(HREmployeeStatutoryID).filter(HREmployeeStatutoryID.organization_id == system_org_id).delete()
            db.query(HRPackStatutoryRule).filter(HRPackStatutoryRule.organization_id == system_org_id).delete()
            db.query(HRPackLeaveType).filter(HRPackLeaveType.organization_id == system_org_id).delete()
            db.query(HRPackFilingTemplate).filter(HRPackFilingTemplate.organization_id == system_org_id).delete()
            db.query(HRCompliancePack).filter(HRCompliancePack.organization_id == system_org_id).delete()
            db.query(HRLegalEntity).filter(HRLegalEntity.organization_id == system_org_id).delete()
            db.delete(existing_sys)
            db.commit()
            print("Previous system organization data cleaned up.")

        sys_org = Organization(
            id=system_org_id,
            name="System Scheduler Organization",
            subscription_plan="Enterprise",
            is_active=True
        )
        db.add(sys_org)
        db.flush()

        # Common password hash
        common_password = hash_password("password123")

        # ==========================================
        # SEED ORG A: Acme Corp
        # ==========================================
        print("\nSeeding new demo data under 'Acme Corp'...")
        org_a = Organization(name="Acme Corp", subscription_plan="Enterprise", is_active=True)
        db.add(org_a)
        db.flush()

        eng_dept = Department(organization_id=org_a.id, name="Engineering")
        sales_dept = Department(organization_id=org_a.id, name="Sales")
        db.add_all([eng_dept, sales_dept])
        db.flush()

        permissions_list = [
            "employee:create", "employee:read", "employee:list",
            "employee:view_all", "employee:view_reports",
            "location:create", "location:read", "location:list",
            "leave:create", "leave:read", "leave:list", "leave:approve",
            "payroll:create", "payroll:read", "payroll:list", "payroll:process", "payroll:approve",
            "asset:create", "asset:read", "asset:list",
            "department:create", "department:read", "department:list",
            "attendance:create", "attendance:read", "attendance:list",
            "document:create", "document:read", "document:list",
            "training:create", "training:read", "training:list", "training:enroll", "training:read_enrollment", "training:list_enrollments",
            "performance:create", "performance:read", "performance:list",
            "audit:read", "audit:list",
            "notification:create", "notification:read", "notification:list", "notification:update",
            "org:create", "org:read", "org:list",
            "designation:create", "designation:read", "designation:list",
            "shift:create", "shift:read", "shift:list",
            "holiday:create", "holiday:read", "holiday:list",
            "travel:create", "travel:read", "travel:list", "travel:approve",
            "expense:create", "expense:read", "expense:list", "expense:approve", "expense:finance_approve",
            "recruiting:create", "recruiting:read", "recruiting:list", "recruiting:update", "recruiting:delete", "recruiting:approve", "recruiting:scorecard", "recruiting:offer", "recruiting:refer",
            "onboarding:create", "onboarding:read", "onboarding:list", "onboarding:update", "onboarding:delete", "offboarding:create", "offboarding:read", "offboarding:list", "offboarding:update", "offboarding:delete", "exit_interview:create", "exit_interview:read", "exit_interview:update", "exit_interview:delete",
            "onboarding:template_read", "onboarding:template_write", "offboarding:template_read", "offboarding:template_write",
            "performance:cycle_write", "performance:cycle_read", "performance:goal_write", "performance:goal_read", "performance:feedback_write", "performance:feedback_read", "performance:review_write", "performance:review_read", "performance:calibrate", "performance:pip_write", "performance:pip_read",
            "health_safety:incident_read", "health_safety:incident_write",
            "health_safety:case_read", "health_safety:case_write",
            "health_safety:rehab_read", "health_safety:rehab_write",
            "health_safety:accommodation_read", "health_safety:accommodation_write",
            "health_safety:cert_read", "health_safety:cert_write",
            "health_safety:comp_read", "health_safety:comp_write",
            "health_safety:ergo_read", "health_safety:ergo_write",
            "health_safety:eap_read", "health_safety:eap_write",
            "health_safety:compliance_read", "health_safety:compliance_write",
            "employee_relations:read", "employee_relations:write",
            "compliance:read", "compliance:write", "compliance:list", "compliance:create", "compliance:update",
            "analytics:read",
            "engagement:read", "engagement:write",
            "helpdesk:read", "helpdesk:write",
            "mobility:read", "mobility:write",
            "benefits:read", "benefits:write",
            "contractors:read", "contractors:write",
            "fleet:read", "fleet:write",
            "loa:read", "loa:write",
            "role:create", "role:read", "role:list",
            "permission:create", "permission:read", "permission:list"
        ]
        
        perm_objs_a = {}
        for perm_name in permissions_list:
            p = Permission(organization_id=org_a.id, name=perm_name)
            db.add(p)
            perm_objs_a[perm_name] = p
        db.flush()
 
        admin_role_a = Role(organization_id=org_a.id, name="Administrator", description="Full administrative access")
        manager_role_a = Role(organization_id=org_a.id, name="Manager", description="Departmental manager access")
        emp_role_a = Role(organization_id=org_a.id, name="Employee", description="Standard employee access")
        recruiter_role_a = Role(organization_id=org_a.id, name="Recruiter", description="Recruiter access")
        hs_role_a = Role(organization_id=org_a.id, name="Health & Safety Officer", description="Health and safety management access")
        ethics_role_a = Role(organization_id=org_a.id, name="Ethics/Compliance Officer", description="Ethics and compliance case access")
        db.add_all([admin_role_a, manager_role_a, emp_role_a, recruiter_role_a, hs_role_a, ethics_role_a])
        db.flush()
 
        health_safety_perms = [
            "health_safety:incident_read", "health_safety:incident_write",
            "health_safety:case_read", "health_safety:case_write",
            "health_safety:rehab_read", "health_safety:rehab_write",
            "health_safety:accommodation_read", "health_safety:accommodation_write",
            "health_safety:cert_read", "health_safety:cert_write",
            "health_safety:comp_read", "health_safety:comp_write",
            "health_safety:ergo_read", "health_safety:ergo_write",
            "health_safety:eap_read", "health_safety:eap_write",
            "health_safety:compliance_read", "health_safety:compliance_write"
        ]

        for p_obj in perm_objs_a.values():
            if p_obj.name not in health_safety_perms and p_obj.name not in ["employee_relations:read", "employee_relations:write"]:
                db.execute(role_permissions.insert().values(role_id=admin_role_a.id, permission_id=p_obj.id, organization_id=org_a.id))
 
        for p_name in health_safety_perms:
            db.execute(role_permissions.insert().values(role_id=hs_role_a.id, permission_id=perm_objs_a[p_name].id, organization_id=org_a.id))

        for p_name in ["employee_relations:read", "employee_relations:write", "compliance:read", "compliance:write", "compliance:list"]:
            db.execute(role_permissions.insert().values(role_id=ethics_role_a.id, permission_id=perm_objs_a[p_name].id, organization_id=org_a.id))

        manager_perms = [
            "employee:read", "employee:list", "employee:view_reports", "leave:create", "leave:read", "leave:list", "leave:approve",
            "department:read", "department:list", "document:read", "document:list", "travel:create", "travel:read", "travel:list",
            "travel:approve", "expense:create", "expense:read", "expense:list", "expense:approve", "payroll:read", "payroll:list",
            "performance:cycle_read", "performance:goal_write", "performance:goal_read", "performance:feedback_write",
            "performance:feedback_read", "performance:review_write", "performance:review_read", "performance:calibrate",
            "performance:pip_write", "performance:pip_read",
            "health_safety:incident_read", "health_safety:incident_write", "health_safety:case_read",
            "health_safety:rehab_read", "health_safety:accommodation_read", "health_safety:accommodation_write",
            "health_safety:cert_read", "health_safety:comp_read", "health_safety:ergo_read", "health_safety:ergo_write",
            "health_safety:eap_read",
            "employee_relations:read", "employee_relations:write", "compliance:read",
            "engagement:read", "helpdesk:read", "helpdesk:write", "mobility:read", "benefits:read", "contractors:read", "fleet:read"
        ]
        for p_name in manager_perms:
            db.execute(role_permissions.insert().values(role_id=manager_role_a.id, permission_id=perm_objs_a[p_name].id, organization_id=org_a.id))
 
        employee_perms = [
            "employee:read", "leave:create", "leave:read", "leave:list", "department:read", "document:read", "document:list",
            "travel:create", "travel:read", "travel:list", "expense:create", "expense:read", "expense:list", "payroll:read",
            "payroll:list", "recruiting:refer", "recruiting:scorecard", "onboarding:read", "onboarding:update",
            "performance:cycle_read", "performance:goal_write", "performance:goal_read", "performance:feedback_write",
            "performance:feedback_read", "performance:review_write", "performance:review_read", "performance:pip_read",
            "health_safety:incident_read", "health_safety:incident_write", "health_safety:case_read",
            "health_safety:rehab_read", "health_safety:accommodation_read", "health_safety:accommodation_write",
            "health_safety:cert_read", "health_safety:comp_read", "health_safety:ergo_read", "health_safety:ergo_write",
            "health_safety:eap_read",
            "employee_relations:read", "employee_relations:write", "compliance:read",
            "engagement:read", "helpdesk:read", "helpdesk:write", "mobility:read", "benefits:read", "contractors:read", "fleet:read"
        ]
        for p_name in employee_perms:
            db.execute(role_permissions.insert().values(role_id=emp_role_a.id, permission_id=perm_objs_a[p_name].id, organization_id=org_a.id))
 
        recruiter_perms = [
            "employee:read", "employee:list", "department:read", "department:list", "recruiting:create", "recruiting:read",
            "recruiting:list", "recruiting:update", "recruiting:delete", "recruiting:scorecard", "recruiting:offer",
            "document:create", "document:read", "document:list", "onboarding:create", "onboarding:read", "onboarding:list",
            "onboarding:update", "onboarding:delete", "offboarding:create", "offboarding:read", "offboarding:list",
            "offboarding:update", "offboarding:delete", "exit_interview:create", "exit_interview:read", "exit_interview:update",
            "exit_interview:delete", "onboarding:template_read", "onboarding:template_write", "offboarding:template_read",
            "offboarding:template_write", "performance:cycle_write", "performance:cycle_read", "performance:goal_write",
            "performance:goal_read", "performance:feedback_write", "performance:feedback_read", "performance:review_write",
            "performance:review_read", "performance:calibrate", "performance:pip_write", "performance:pip_read"
        ]
        for p_name in recruiter_perms:
            db.execute(role_permissions.insert().values(role_id=recruiter_role_a.id, permission_id=perm_objs_a[p_name].id, organization_id=org_a.id))

        # Seed Designation for Org A
        dev_desig_a = Designation(organization_id=org_a.id, name="Developer")
        db.add(dev_desig_a)
        db.flush()

        from app.database.models.expense import HRPerDiemPolicy
        from decimal import Decimal
        policy_dom_a = HRPerDiemPolicy(
            organization_id=org_a.id,
            designation_id=dev_desig_a.id,
            destination_tier="Domestic",
            daily_rate=Decimal("100.00"),
            currency="USD"
        )
        policy_int_a = HRPerDiemPolicy(
            organization_id=org_a.id,
            designation_id=dev_desig_a.id,
            destination_tier="International",
            daily_rate=Decimal("250.00"),
            currency="USD"
        )
        db.add_all([policy_dom_a, policy_int_a])
        db.flush()

        # Seed India Compliance Pack for Org A
        from app.database.models.compliance_pack import (
            HRLegalEntity, HREmployeeStatutoryID, HRCompliancePack,
            HRPackStatutoryRule, HRPackLeaveType, HRPackFilingTemplate
        )
        from app.security.encryption.sensitive import encrypt_value

        le_a = HRLegalEntity(
            organization_id=org_a.id,
            entity_name="Acme India Pvt Ltd",
            country_code="IN",
            registered_address="123 Tech Park, Mumbai, MH, India",
            statutory_ids={"PAN": "AACCA1234B", "TAN": "MUM12345C", "GSTIN": "27AACCA1234B1Z2"},
            locale="en_IN",
            date_format="YYYY-MM-DD",
            number_format="en-IN"
        )
        db.add(le_a)
        db.flush()

        pack_in = HRCompliancePack(
            organization_id=org_a.id,
            pack_name="India Pack",
            country_code="IN",
            version="1.0",
            effective_from=date(2026, 1, 1)
        )
        db.add(pack_in)
        db.flush()

        pf_rule = HRPackStatutoryRule(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            rule_type="PF",
            rule_definition={"rate": 0.12, "employee_rate": 0.12, "employer_rate": 0.12}
        )
        esi_rule = HRPackStatutoryRule(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            rule_type="ESI",
            rule_definition={"rate": 0.0075, "employer_rate": 0.0325, "wage_ceiling": 21000.0}
        )
        pt_rule = HRPackStatutoryRule(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            rule_type="PT",
            rule_definition={
                "slabs": {
                    "Maharashtra": [
                        {"limit": 7500, "amount": 0},
                        {"limit": 10000, "amount": 175},
                        {"limit": 99999999, "amount": 200}
                    ],
                    "Karnataka": [
                        {"limit": 15000, "amount": 0},
                        {"limit": 25000, "amount": 150},
                        {"limit": 99999999, "amount": 200}
                    ],
                    "default": [
                        {"limit": 99999999, "amount": 0}
                    ]
                }
            }
        )
        lwf_rule = HRPackStatutoryRule(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            rule_type="LWF",
            rule_definition={
                "slabs": {
                    "Maharashtra": {"employee_amount": 25.0, "employer_amount": 75.0},
                    "Karnataka": {"employee_amount": 20.0, "employer_amount": 40.0},
                    "default": {"employee_amount": 0.0, "employer_amount": 0.0}
                }
            }
        )
        tds_rule = HRPackStatutoryRule(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            rule_type="TDS",
            rule_definition={
                "standard_deduction": 50000.0,
                "slabs": [
                    {"income_from": 0, "income_to": 300000, "rate": 0.0},
                    {"income_from": 300000, "income_to": 600000, "rate": 0.05},
                    {"income_from": 600000, "income_to": 900000, "rate": 0.10},
                    {"income_from": 900000, "income_to": 1200000, "rate": 0.15},
                    {"income_from": 1200000, "income_to": 1500000, "rate": 0.20},
                    {"income_from": 1500000, "income_to": 999999999, "rate": 0.30}
                ]
            }
        )
        bonus_rule = HRPackStatutoryRule(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            rule_type="Bonus",
            rule_definition={"eligibility_ceiling": 21000.0, "calculation_ceiling": 7000.0, "rate": 0.0833}
        )
        gratuity_rule = HRPackStatutoryRule(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            rule_type="Gratuity",
            rule_definition={"accrual_rate": 0.048, "days_per_month": 26, "statutory_days": 15}
        )
        lc50_rule = HRPackStatutoryRule(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            rule_type="LabourCodes50Rule",
            rule_definition={"enabled": True, "ratio": 0.50}
        )
        db.add_all([pf_rule, esi_rule, pt_rule, lwf_rule, tds_rule, bonus_rule, gratuity_rule, lc50_rule])

        mat_leave = HRPackLeaveType(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            leave_type_name="Maternity Leave",
            statutory_minimum=182,
            is_mandatory=True
        )
        db.add(mat_leave)

        temp_24q = HRPackFilingTemplate(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            filing_name="Form 24Q",
            recurrence="Quarterly",
            format_reference={"format": "PDF/e-Filing", "fields": ["PAN", "Gross Salary", "TDS Amount"]}
        )
        temp_ecr = HRPackFilingTemplate(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            filing_name="ECR",
            recurrence="Monthly",
            format_reference={"format": "Text/CSV", "fields": ["UAN", "Gross Wages", "EPF Share"]}
        )
        temp_f16 = HRPackFilingTemplate(
            organization_id=org_a.id,
            pack_id=pack_in.id,
            filing_name="Form 16",
            recurrence="Annual",
            format_reference={"format": "PDF", "fields": ["PAN", "Tax Paid", "Assessment Year"]}
        )
        db.add_all([temp_24q, temp_ecr, temp_f16])
        db.flush()

        rajesh = Employee(organization_id=org_a.id, email="rajesh.kumar@acme.com", password_hash=common_password, first_name="Rajesh", last_name="Kumar", department_id=eng_dept.id, designation_id=dev_desig_a.id, is_active=True, legal_entity_id=le_a.id, country_code="IN", work_location="Maharashtra")
        db.add(rajesh)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=rajesh.id, role_id=admin_role_a.id, organization_id=org_a.id))

        priya = Employee(organization_id=org_a.id, email="priya.sharma@acme.com", password_hash=common_password, first_name="Priya", last_name="Sharma", department_id=eng_dept.id, designation_id=dev_desig_a.id, is_active=True, legal_entity_id=le_a.id, country_code="IN", work_location="Karnataka")
        db.add(priya)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=priya.id, role_id=manager_role_a.id, organization_id=org_a.id))
        db.execute(employee_roles.insert().values(employee_id=priya.id, role_id=recruiter_role_a.id, organization_id=org_a.id))

        rahul = Employee(organization_id=org_a.id, email="rahul.mehta@acme.com", password_hash=common_password, first_name="Rahul", last_name="Mehta", department_id=eng_dept.id, designation_id=dev_desig_a.id, is_active=True, legal_entity_id=le_a.id, country_code="IN", work_location="Maharashtra")
        sneha = Employee(organization_id=org_a.id, email="sneha.reddy@acme.com", password_hash=common_password, first_name="Sneha", last_name="Reddy", department_id=eng_dept.id, designation_id=dev_desig_a.id, is_active=True, legal_entity_id=le_a.id, country_code="IN", work_location="Karnataka")
        amit = Employee(organization_id=org_a.id, email="amit.patel@acme.com", password_hash=common_password, first_name="Amit", last_name="Patel", department_id=sales_dept.id, designation_id=dev_desig_a.id, is_active=True, legal_entity_id=le_a.id, country_code="IN", work_location="Karnataka")
        vikram = Employee(organization_id=org_a.id, email="vikram.singh@acme.com", password_hash=common_password, first_name="Vikram", last_name="Singh", department_id=sales_dept.id, designation_id=dev_desig_a.id, is_active=True, legal_entity_id=le_a.id, country_code="IN", work_location="Karnataka")
        db.add_all([rahul, sneha, amit, vikram])
        db.flush()

        # Seed statutory IDs (encrypted)
        for emp_idx, emp_obj in enumerate([rajesh, priya, rahul, sneha, amit, vikram]):
            pan_val = f"ABCDE{1234 + emp_idx}F"
            uan_val = f"10098765{1234 + emp_idx}"
            
            pan_id = HREmployeeStatutoryID(
                organization_id=org_a.id,
                employee_id=emp_obj.id,
                id_type="PAN",
                id_value=encrypt_value(pan_val)
            )
            uan_id = HREmployeeStatutoryID(
                organization_id=org_a.id,
                employee_id=emp_obj.id,
                id_type="UAN",
                id_value=encrypt_value(uan_val)
            )
            db.add_all([pan_id, uan_id])
        db.flush()

        for emp in [rahul, sneha, amit, vikram]:
            db.execute(employee_roles.insert().values(employee_id=emp.id, role_id=emp_role_a.id, organization_id=org_a.id))

        db.execute(employee_roles.insert().values(employee_id=sneha.id, role_id=recruiter_role_a.id, organization_id=org_a.id))
        db.execute(employee_roles.insert().values(employee_id=sneha.id, role_id=hs_role_a.id, organization_id=org_a.id))
        db.execute(employee_roles.insert().values(employee_id=sneha.id, role_id=ethics_role_a.id, organization_id=org_a.id))

        eng_dept.manager_id = priya.id
        db.flush()

        leaves_a = [
            Leave(organization_id=org_a.id, employee_id=rahul.id, leave_type="Sick", start_date=date(2026, 7, 10), end_date=date(2026, 7, 12), status="Approved", approved_by=priya.id),
            Leave(organization_id=org_a.id, employee_id=sneha.id, leave_type="Annual", start_date=date(2026, 8, 1), end_date=date(2026, 8, 15), status="Pending"),
            Leave(organization_id=org_a.id, employee_id=amit.id, leave_type="Casual", start_date=date(2026, 7, 20), end_date=date(2026, 7, 21), status="Approved", approved_by=priya.id),
            Leave(organization_id=org_a.id, employee_id=vikram.id, leave_type="Sick", start_date=date(2026, 7, 15), end_date=date(2026, 7, 16), status="Pending")
        ]
        db.add_all(leaves_a)
        db.flush()

        # ==========================================
        # SEED TALENT & COMPLIANCE (Prompt 2/5)
        # ==========================================
        print("Seeding Talent & Compliance records for Acme Corp...")
        from app.database.models.talent_lifecycle_compliance import (
            HRJobGrade, HRJobFamily, HRSkill, HRDesignationSkill, HREmployeeSkill,
            HRPoshCommitteeMember, HRPoshComplaint, HRPoshComplaintCommitteeMember,
            HRPoshAnnualTraining, HRContractLabourEngagement, HRDpdpConsentRecord,
            HRDpdpBreachLog, HRBackgroundVerificationCheck
        )

        # 1. Job Grades
        grade_g1 = HRJobGrade(organization_id=org_a.id, grade_name="G1 - Associate", grade_level=1, description="Entry Level")
        grade_g2 = HRJobGrade(organization_id=org_a.id, grade_name="G2 - Senior", grade_level=2, description="Mid Level")
        grade_g3 = HRJobGrade(organization_id=org_a.id, grade_name="G3 - Principal", grade_level=3, description="Lead Level")
        db.add_all([grade_g1, grade_g2, grade_g3])
        db.flush()

        # Update designation and employees
        dev_desig_a.job_grade_id = grade_g2.id
        db.add(dev_desig_a)
        for emp in [rajesh, priya, rahul, sneha, amit, vikram]:
            emp.job_grade_id = grade_g2.id
            db.add(emp)
        db.flush()

        # 2. Job Families
        fam_eng = HRJobFamily(organization_id=org_a.id, family_name="Engineering", description="Software development and QA")
        fam_sales = HRJobFamily(organization_id=org_a.id, family_name="Sales", description="Sales and customer success")
        db.add_all([fam_eng, fam_sales])
        db.flush()

        dev_desig_a.job_family_id = fam_eng.id
        db.add(dev_desig_a)
        for emp in [rajesh, priya, rahul, sneha]:
            emp.job_family_id = fam_eng.id
            db.add(emp)
        for emp in [amit, vikram]:
            emp.job_family_id = fam_sales.id
            db.add(emp)
        db.flush()

        # 3. Skills Taxonomy
        skill_python = HRSkill(organization_id=org_a.id, skill_name="Python Programming", category="Technical")
        skill_sql = HRSkill(organization_id=org_a.id, skill_name="SQL Database design", category="Technical")
        skill_negotiate = HRSkill(organization_id=org_a.id, skill_name="B2B Negotiation", category="Domain")
        skill_leader = HRSkill(organization_id=org_a.id, skill_name="Team Leadership", category="Behavioral")
        db.add_all([skill_python, skill_sql, skill_negotiate, skill_leader])
        db.flush()

        # Designation Skills
        ds1 = HRDesignationSkill(organization_id=org_a.id, designation_id=dev_desig_a.id, skill_id=skill_python.id, is_required=True)
        ds2 = HRDesignationSkill(organization_id=org_a.id, designation_id=dev_desig_a.id, skill_id=skill_sql.id, is_required=False)
        db.add_all([ds1, ds2])

        # Employee Skills
        es1 = HREmployeeSkill(organization_id=org_a.id, employee_id=rahul.id, skill_id=skill_python.id, proficiency_level="Expert", self_assessed=True, manager_validated=True)
        es2 = HREmployeeSkill(organization_id=org_a.id, employee_id=vikram.id, skill_id=skill_negotiate.id, proficiency_level="Intermediate", self_assessed=True, manager_validated=False)
        db.add_all([es1, es2])

        # 4. POSH Committee
        # Presiding Officer (woman, senior)
        posh_po = HRPoshCommitteeMember(organization_id=org_a.id, legal_entity_id=le_a.id, employee_id=sneha.id, role_on_committee="Presiding Officer", term_start=date(2026, 1, 1))
        # Member (Priya Sharma)
        posh_mem = HRPoshCommitteeMember(organization_id=org_a.id, legal_entity_id=le_a.id, employee_id=priya.id, role_on_committee="Member", term_start=date(2026, 1, 1))
        # External Member (Rajesh Kumar)
        posh_ext = HRPoshCommitteeMember(organization_id=org_a.id, legal_entity_id=le_a.id, employee_id=rajesh.id, role_on_committee="External Member", term_start=date(2026, 1, 1))
        db.add_all([posh_po, posh_mem, posh_ext])

        # 5. POSH Annual Training
        posh_train = HRPoshAnnualTraining(organization_id=org_a.id, legal_entity_id=le_a.id, training_year=2026, employees_trained_count=4, completion_status="Completed", filing_status="Filed")
        db.add(posh_train)

        # 6. CLRA Engagements
        clra_eng = HRContractLabourEngagement(
            organization_id=org_a.id,
            legal_entity_id=le_a.id,
            principal_employer_reference="PE-12345",
            contractor_name="Fast Staffing Solutions",
            contractor_license_number="LIC-CLRA-2026-09",
            workers_count=25,  # >= 20 triggers CLRA threshold
            engagement_start=date(2026, 1, 1)
        )
        db.add(clra_eng)

        # 7. DPDP Consent Records
        consent1 = HRDpdpConsentRecord(organization_id=org_a.id, employee_id=rahul.id, consent_purpose="Payroll Processing", consented_at=datetime.now(timezone.utc), consent_version="1.0")
        consent2 = HRDpdpConsentRecord(organization_id=org_a.id, employee_id=vikram.id, consent_purpose="Background Verification", consented_at=datetime.now(timezone.utc), consent_version="1.0")
        db.add_all([consent1, consent2])

        # 8. BGV Checks
        bgv_check1 = HRBackgroundVerificationCheck(
            organization_id=org_a.id,
            employee_id=rahul.id,
            check_type="Education",
            vendor_reference="FirstAdvantage-ED-876",
            status="Cleared",
            initiated_at=datetime.now(timezone.utc) - timedelta(days=15),
            completed_at=datetime.now(timezone.utc) - timedelta(days=10),
            result_summary="Degree verified from Mumbai University."
        )
        db.add(bgv_check1)
        db.flush()

        # 9. Review Cycle & Goals & PIP & Disciplinary Action
        from app.database.models.talent import HRReviewCycle, HRGoal, HRPIP
        from app.database.models.employee_relations import HRDisciplinaryAction
        from app.database.models.health_safety import HROccupationalHealthCase, HRRehabCase
        from app.database.models.loa import HRLoaCase, HRLoaDocumentation, HRLoaExtension

        cycle = HRReviewCycle(
            organization_id=org_a.id,
            name="H1 2026 Review Cycle",
            period_start=date(2026, 1, 1),
            period_end=date(2026, 6, 30),
            status="Open"
        )
        db.add(cycle)
        db.flush()

        goal = HRGoal(
            organization_id=org_a.id,
            employee_id=rahul.id,
            review_cycle_id=cycle.id,
            description="Master Python and software design patterns",
            target_metric="Complete Python design patterns course",
            weight=Decimal("50.00"),
            status="Active",
            skill_id=skill_python.id
        )
        db.add(goal)
        db.flush()

        pip = HRPIP(
            organization_id=org_a.id,
            employee_id=rahul.id,
            reason="Performance below expectations in H1",
            goals_to_address="Improve test coverage and complete tasks on time",
            start_date=date(2026, 7, 1),
            target_end_date=date(2026, 9, 30),
            check_in_frequency="Weekly",
            created_by=priya.id
        )
        db.add(pip)
        db.flush()

        dis_action = HRDisciplinaryAction(
            organization_id=org_a.id,
            employee_id=rahul.id,
            action_type="Written Warning",
            reason="Performance issues leading to PIP",
            issued_by=priya.id,
            pip_id=pip.id
        )
        db.add(dis_action)

        # 10. Health Safety Cases & LOA Cases
        oh_case = HROccupationalHealthCase(
            organization_id=org_a.id,
            employee_id=rahul.id,
            case_status="Open",
            opened_at=datetime.now(timezone.utc) - timedelta(days=10)
        )
        db.add(oh_case)
        db.flush()

        rehab = HRRehabCase(
            organization_id=org_a.id,
            occupational_health_case_id=oh_case.id,
            employee_id=rahul.id,
            status="Open",
            expected_duration="3 months",
            notes="Physical therapy for recovery"
        )
        db.add(rehab)
        db.flush()

        loa_case = HRLoaCase(
            organization_id=org_a.id,
            employee_id=rahul.id,
            loa_type="Extended Medical",
            start_date=date(2026, 7, 1),
            expected_end_date=date(2026, 8, 31),
            status="Active",
            job_protection_status="Protected",
            linked_rehab_case_id=rehab.id
        )
        db.add(loa_case)
        db.flush()

        loa_doc = HRLoaDocumentation(
            organization_id=org_a.id,
            loa_case_id=loa_case.id,
            document_type="Medical Certificate"
        )
        db.add(loa_doc)

        loa_ext = HRLoaExtension(
            organization_id=org_a.id,
            loa_case_id=loa_case.id,
            requested_new_end_date=date(2026, 9, 15),
            approved=False,
            reason="Additional physical therapy recovery required"
        )
        db.add(loa_ext)
        db.flush()

        # ==========================================
        # SEED ORG B: Globex Corp
        # ==========================================
        print("Seeding new demo data under 'Globex Corp'...")
        org_b = Organization(name="Globex Corp", subscription_plan="Enterprise", is_active=True)
        db.add(org_b)
        db.flush()

        ops_dept = Department(organization_id=org_b.id, name="Operations")
        mkt_dept = Department(organization_id=org_b.id, name="Marketing")
        db.add_all([ops_dept, mkt_dept])
        db.flush()

        perm_objs_b = {}
        for perm_name in permissions_list:
            p = Permission(organization_id=org_b.id, name=perm_name)
            db.add(p)
            perm_objs_b[perm_name] = p
        db.flush()

        admin_role_b = Role(organization_id=org_b.id, name="Administrator", description="Full administrative access")
        manager_role_b = Role(organization_id=org_b.id, name="Manager", description="Departmental manager access")
        emp_role_b = Role(organization_id=org_b.id, name="Employee", description="Standard employee access")
        recruiter_role_b = Role(organization_id=org_b.id, name="Recruiter", description="Recruiter access")
        hs_role_b = Role(organization_id=org_b.id, name="Health & Safety Officer", description="Health and safety management access")
        ethics_role_b = Role(organization_id=org_b.id, name="Ethics/Compliance Officer", description="Ethics and compliance case access")
        db.add_all([admin_role_b, manager_role_b, emp_role_b, recruiter_role_b, hs_role_b, ethics_role_b])
        db.flush()

        for p_obj in perm_objs_b.values():
            if p_obj.name not in health_safety_perms and p_obj.name not in ["employee_relations:read", "employee_relations:write"]:
                db.execute(role_permissions.insert().values(role_id=admin_role_b.id, permission_id=p_obj.id, organization_id=org_b.id))

        for p_name in health_safety_perms:
            db.execute(role_permissions.insert().values(role_id=hs_role_b.id, permission_id=perm_objs_b[p_name].id, organization_id=org_b.id))

        for p_name in ["employee_relations:read", "employee_relations:write", "compliance:read", "compliance:write"]:
            db.execute(role_permissions.insert().values(role_id=ethics_role_b.id, permission_id=perm_objs_b[p_name].id, organization_id=org_b.id))

        for p_name in manager_perms:
            db.execute(role_permissions.insert().values(role_id=manager_role_b.id, permission_id=perm_objs_b[p_name].id, organization_id=org_b.id))

        for p_name in employee_perms:
            db.execute(role_permissions.insert().values(role_id=emp_role_b.id, permission_id=perm_objs_b[p_name].id, organization_id=org_b.id))

        for p_name in recruiter_perms:
            db.execute(role_permissions.insert().values(role_id=recruiter_role_b.id, permission_id=perm_objs_b[p_name].id, organization_id=org_b.id))

        # Seed Designation for Org B
        dev_desig_b = Designation(organization_id=org_b.id, name="Developer")
        db.add(dev_desig_b)
        db.flush()

        policy_dom_b = HRPerDiemPolicy(
            organization_id=org_b.id,
            designation_id=dev_desig_b.id,
            destination_tier="Domestic",
            daily_rate=Decimal("100.00"),
            currency="USD"
        )
        policy_int_b = HRPerDiemPolicy(
            organization_id=org_b.id,
            designation_id=dev_desig_b.id,
            destination_tier="International",
            daily_rate=Decimal("250.00"),
            currency="USD"
        )
        db.add_all([policy_dom_b, policy_int_b])
        db.flush()

        le_b = HRLegalEntity(
            organization_id=org_b.id,
            entity_name="Globex US Inc",
            country_code="US",
            registered_address="456 Wall Street, New York, NY, USA",
            statutory_ids={"EIN": "12-3456789"},
            locale="en_US",
            date_format="YYYY-MM-DD",
            number_format="en-US"
        )
        db.add(le_b)
        db.flush()

        pack_us = HRCompliancePack(
            organization_id=org_b.id,
            pack_name="US Pack",
            country_code="US",
            version="1.0",
            effective_from=date(2026, 1, 1)
        )
        db.add(pack_us)
        db.flush()

        sanjay = Employee(organization_id=org_b.id, email="sanjay.patel@globex.com", password_hash=common_password, first_name="Sanjay", last_name="Patel", department_id=ops_dept.id, designation_id=dev_desig_b.id, is_active=True, legal_entity_id=le_b.id, country_code="US", work_location="New York")
        db.add(sanjay)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=sanjay.id, role_id=admin_role_b.id, organization_id=org_b.id))

        deepa = Employee(organization_id=org_b.id, email="deepa.nair@globex.com", password_hash=common_password, first_name="Deepa", last_name="Nair", department_id=ops_dept.id, designation_id=dev_desig_b.id, is_active=True, legal_entity_id=le_b.id, country_code="US", work_location="New York")
        db.add(deepa)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=deepa.id, role_id=manager_role_b.id, organization_id=org_b.id))
        db.execute(employee_roles.insert().values(employee_id=deepa.id, role_id=recruiter_role_b.id, organization_id=org_b.id))

        rohan = Employee(organization_id=org_b.id, email="rohan.das@globex.com", password_hash=common_password, first_name="Rohan", last_name="Das", department_id=ops_dept.id, designation_id=dev_desig_b.id, is_active=True, legal_entity_id=le_b.id, country_code="US", work_location="New York")
        nisha = Employee(organization_id=org_b.id, email="nisha.iyer@globex.com", password_hash=common_password, first_name="Nisha", last_name="Iyer", department_id=mkt_dept.id, designation_id=dev_desig_b.id, is_active=True, legal_entity_id=le_b.id, country_code="US", work_location="New York")
        arjun = Employee(organization_id=org_b.id, email="arjun.rao@globex.com", password_hash=common_password, first_name="Arjun", last_name="Rao", department_id=mkt_dept.id, designation_id=dev_desig_b.id, is_active=True, legal_entity_id=le_b.id, country_code="US", work_location="New York")
        db.add_all([rohan, nisha, arjun])
        db.flush()

        for emp in [rohan, nisha, arjun]:
            db.execute(employee_roles.insert().values(employee_id=emp.id, role_id=emp_role_b.id, organization_id=org_b.id))

        ops_dept.manager_id = deepa.id
        db.flush()

        leaves_b = [
            Leave(organization_id=org_b.id, employee_id=rohan.id, leave_type="Sick", start_date=date(2026, 7, 10), end_date=date(2026, 7, 12), status="Approved", approved_by=deepa.id),
            Leave(organization_id=org_b.id, employee_id=nisha.id, leave_type="Annual", start_date=date(2026, 8, 1), end_date=date(2026, 8, 15), status="Pending"),
            Leave(organization_id=org_b.id, employee_id=arjun.id, leave_type="Casual", start_date=date(2026, 7, 20), end_date=date(2026, 7, 21), status="Approved", approved_by=deepa.id),
            Leave(organization_id=org_b.id, employee_id=deepa.id, leave_type="Sick", start_date=date(2026, 7, 15), end_date=date(2026, 7, 16), status="Pending")
        ]
        db.add_all(leaves_b)

        # Seed Payroll Rules and structures
        from app.database.models.payroll import HRStatutoryRule, HRTaxSlab, HRSalaryStructure
        
        # 1. Statutory Rules for Org A
        pf_a = HRStatutoryRule(organization_id=org_a.id, rule_type="PF", country_code="IN", rate=Decimal("0.12"), effective_from=date(2026, 1, 1))
        esi_a = HRStatutoryRule(organization_id=org_a.id, rule_type="ESI", country_code="IN", rate=Decimal("0.0075"), slab_reference="21000.00", effective_from=date(2026, 1, 1))
        db.add_all([pf_a, esi_a])
        
        # 2. Statutory Rules for Org B
        pf_b = HRStatutoryRule(organization_id=org_b.id, rule_type="PF", country_code="IN", rate=Decimal("0.12"), effective_from=date(2026, 1, 1))
        esi_b = HRStatutoryRule(organization_id=org_b.id, rule_type="ESI", country_code="IN", rate=Decimal("0.0075"), slab_reference="21000.00", effective_from=date(2026, 1, 1))
        db.add_all([pf_b, esi_b])

        # 3. Tax Slabs for Org A
        slabs_a = [
            HRTaxSlab(organization_id=org_a.id, country_code="IN", income_from=Decimal("0.00"), income_to=Decimal("300000.00"), rate=Decimal("0.00"), effective_from=date(2026, 1, 1)),
            HRTaxSlab(organization_id=org_a.id, country_code="IN", income_from=Decimal("300000.00"), income_to=Decimal("600000.00"), rate=Decimal("0.05"), effective_from=date(2026, 1, 1)),
            HRTaxSlab(organization_id=org_a.id, country_code="IN", income_from=Decimal("600000.00"), income_to=Decimal("900000.00"), rate=Decimal("0.10"), effective_from=date(2026, 1, 1)),
            HRTaxSlab(organization_id=org_a.id, country_code="IN", income_from=Decimal("900000.00"), income_to=None, rate=Decimal("0.15"), effective_from=date(2026, 1, 1))
        ]
        db.add_all(slabs_a)

        # 4. Tax Slabs for Org B
        slabs_b = [
            HRTaxSlab(organization_id=org_b.id, country_code="IN", income_from=Decimal("0.00"), income_to=Decimal("300000.00"), rate=Decimal("0.00"), effective_from=date(2026, 1, 1)),
            HRTaxSlab(organization_id=org_b.id, country_code="IN", income_from=Decimal("300000.00"), income_to=Decimal("600000.00"), rate=Decimal("0.05"), effective_from=date(2026, 1, 1)),
            HRTaxSlab(organization_id=org_b.id, country_code="IN", income_from=Decimal("600000.00"), income_to=Decimal("900000.00"), rate=Decimal("0.10"), effective_from=date(2026, 1, 1)),
            HRTaxSlab(organization_id=org_b.id, country_code="IN", income_from=Decimal("900000.00"), income_to=None, rate=Decimal("0.15"), effective_from=date(2026, 1, 1))
        ]
        db.add_all(slabs_b)
        db.flush()

        # 5. Salary structures for Org A employees
        structs_a = [
            HRSalaryStructure(organization_id=org_a.id, employee_id=rajesh.id, effective_date=date(2026, 1, 1), basic=Decimal("80000.00"), hra=Decimal("40000.00"), allowances=Decimal("30000.00"), bonus=Decimal("10000.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_a.id, employee_id=priya.id, effective_date=date(2026, 1, 1), basic=Decimal("60000.00"), hra=Decimal("30000.00"), allowances=Decimal("20000.00"), bonus=Decimal("5000.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_a.id, employee_id=rahul.id, effective_date=date(2026, 1, 1), basic=Decimal("35000.00"), hra=Decimal("17500.00"), allowances=Decimal("12500.00"), bonus=Decimal("0.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_a.id, employee_id=sneha.id, effective_date=date(2026, 1, 1), basic=Decimal("35000.00"), hra=Decimal("17500.00"), allowances=Decimal("12500.00"), bonus=Decimal("0.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_a.id, employee_id=amit.id, effective_date=date(2026, 1, 1), basic=Decimal("35000.00"), hra=Decimal("17500.00"), allowances=Decimal("12500.00"), bonus=Decimal("0.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_a.id, employee_id=vikram.id, effective_date=date(2026, 1, 1), basic=Decimal("10000.00"), hra=Decimal("5000.00"), allowances=Decimal("3000.00"), bonus=Decimal("0.00"), currency="INR")
        ]
        db.add_all(structs_a)

        # 6. Salary structures for Org B employees
        structs_b = [
            HRSalaryStructure(organization_id=org_b.id, employee_id=sanjay.id, effective_date=date(2026, 1, 1), basic=Decimal("80000.00"), hra=Decimal("40000.00"), allowances=Decimal("30000.00"), bonus=Decimal("10000.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_b.id, employee_id=deepa.id, effective_date=date(2026, 1, 1), basic=Decimal("60000.00"), hra=Decimal("30000.00"), allowances=Decimal("20000.00"), bonus=Decimal("5000.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_b.id, employee_id=rohan.id, effective_date=date(2026, 1, 1), basic=Decimal("35000.00"), hra=Decimal("17500.00"), allowances=Decimal("12500.00"), bonus=Decimal("0.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_b.id, employee_id=nisha.id, effective_date=date(2026, 1, 1), basic=Decimal("35000.00"), hra=Decimal("17500.00"), allowances=Decimal("12500.00"), bonus=Decimal("0.00"), currency="INR"),
            HRSalaryStructure(organization_id=org_b.id, employee_id=arjun.id, effective_date=date(2026, 1, 1), basic=Decimal("35000.00"), hra=Decimal("17500.00"), allowances=Decimal("12500.00"), bonus=Decimal("0.00"), currency="INR")
        ]
        db.add_all(structs_b)

        # Seed HRIS Self-Service Configuration & Admin Tools (Prompt 4/5)
        from app.database.models.admin_config import (
            HRCustomFieldDefinition,
            HRCustomFieldValue,
            HRApprovalChainDefinition,
            HRIntegrationConfig,
        )

        # 1. Custom Field Definitions (Employee Shirt Size)
        shirt_size_def = HRCustomFieldDefinition(
            organization_id=org_a.id,
            entity_type="Employee",
            field_name="Shirt Size",
            field_type="dropdown",
            required=False,
            dropdown_options={"options": ["S", "M", "L", "XL"]}
        )
        db.add(shirt_size_def)
        db.flush()

        # Custom Field Values
        shirt_size_val = HRCustomFieldValue(
            organization_id=org_a.id,
            definition_id=shirt_size_def.id,
            record_id=rahul.id,
            field_value="M"
        )
        db.add(shirt_size_val)

        # 2. Approval Chain (Leave flow requires Manager -> Administrator)
        leave_chain = HRApprovalChainDefinition(
            organization_id=org_a.id,
            applicable_to="Leave",
            steps=["Manager", "Administrator"]
        )
        db.add(leave_chain)

        # 3. Third-party integration configurations
        bgv_integration = HRIntegrationConfig(
            organization_id=org_a.id,
            integration_type="BGV",
            config_values={"vendor": "Checkr", "api_key": "api_key_placeholder"},
            enabled=True
        )
        bank_integration = HRIntegrationConfig(
            organization_id=org_a.id,
            integration_type="PayrollBank",
            config_values={"bank_name": "HDFC", "account_number": "12345"},
            enabled=True
        )
        db.add_all([bgv_integration, bank_integration])

        # 4. Scale Features seeding (Financial Wellness, Transfers, Alumni, Marketplace)
        from app.database.models.scale_features import (
            HRSalaryAdvanceRequest, HREarnedWageAccessRecord, HREmployeeLoan,
            HRWorkforceTransfer, HROrgUnitChange, HRAlumniRecord,
            HRInternalOpportunity, HRMarketplaceMatch
        )
        
        adv_req = HRSalaryAdvanceRequest(
            organization_id=org_a.id,
            employee_id=rahul.id,
            requested_amount=Decimal("1500.00"),
            reason="Medical emergency",
            status="Disbursed",
            recovery_plan={"total_cycles": 3, "deducted_cycles": 0, "amount_per_cycle": 500.0}
        )
        db.add(adv_req)

        emp_loan = HREmployeeLoan(
            organization_id=org_a.id,
            employee_id=rahul.id,
            loan_amount=Decimal("5000.00"),
            interest_rate=Decimal("0.00"),
            tenure_months=10,
            outstanding_balance=Decimal("5000.00"),
            repayment_schedule={"total_installments": 10, "paid_installments": 0, "installment_amount": 500.0}
        )
        db.add(emp_loan)

        ewa_rec = HREarnedWageAccessRecord(
            organization_id=org_a.id,
            employee_id=rahul.id,
            period="2026-07",
            earned_to_date=Decimal("2000.00"),
            accessed_amount=Decimal("500.00")
        )
        db.add(ewa_rec)

        internal_opp = HRInternalOpportunity(
            organization_id=org_a.id,
            title="Senior Python Developer",
            type="Open Role",
            department_id=eng_dept.id,
            required_skills=["Python", "FastAPI", "PostgreSQL"],
            status="Open"
        )
        db.add(internal_opp)

        wf_transfer = HRWorkforceTransfer(
            organization_id=org_a.id,
            employee_id=rahul.id,
            from_legal_entity_id=le_a.id,
            to_legal_entity_id=le_a.id,
            transfer_date=date.today(),
            transfer_type="Individual",
            status="Completed"
        )
        db.add(wf_transfer)

        org_change = HROrgUnitChange(
            organization_id=org_a.id,
            old_structure_reference="Acme Corp Engineering Old",
            new_structure_reference="Acme Corp Engineering New",
            effective_date=date.today(),
            reason="Restructuring for efficiency"
        )
        db.add(org_change)

        db.commit()
        print("All organizations successfully seeded!")
        
        # 8. Print Combined Summary Reference Sheet
        employees_a = [(rajesh, "Administrator", "Engineering"), (priya, "Manager", "Engineering"), (rahul, "Employee", "Engineering"), (sneha, "Employee", "Engineering"), (amit, "Employee", "Sales"), (vikram, "Employee", "Sales")]
        employees_b = [(sanjay, "Administrator", "Operations"), (deepa, "Manager", "Operations"), (rohan, "Employee", "Operations"), (nisha, "Employee", "Marketing"), (arjun, "Employee", "Marketing")]
        
        print("\n" + "="*125)
        print("                                         EERLY HR COMBINED REFERENCE SHEET")
        print("="*125)
        print(f"{'Organization':<15} | {'Employee ID':<38} | {'Email':<24} | {'Role':<13} | {'Department':<12}")
        print("-"*125)
        
        for emp, role, dept in employees_a:
            print(f"{'Acme Corp':<15} | {str(emp.id):<38} | {emp.email:<24} | {role:<13} | {dept:<12}")
        print("-"*125)
        for emp, role, dept in employees_b:
            print(f"{'Globex Corp':<15} | {str(emp.id):<38} | {emp.email:<24} | {role:<13} | {dept:<12}")
            
        print("="*125)
        print("NOTE: All users are seeded with the password: 'password123'")
        
    except Exception as e:
        db.rollback()
        print(f"Error seeding demo data: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    seed_demo_data()
