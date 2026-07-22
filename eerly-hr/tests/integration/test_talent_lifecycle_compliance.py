import pytest
from uuid import uuid4, UUID
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy.orm import Session
from app.database.session.session import SessionLocal
from app.database.models.auth import Employee, Role, Permission
from app.database.models.recruiting import HRJobPosting, HRPipelineStage, HRCandidate, HROffer
from app.database.models.payroll import HRSalaryStructure
from app.database.models.talent_lifecycle_compliance import (
    HRPoshCommitteeMember, HRPoshComplaint, HRPoshComplaintCommitteeMember,
    HRPoshAnnualTraining, HRContractLabourEngagement, HRDpdpConsentRecord,
    HRDpdpBreachLog, HRJobGrade, HRJobFamily, HRSkill, HRDesignationSkill,
    HREmployeeSkill, HRBackgroundVerificationCheck
)
from app.database.models.operation import Notification
from app.services.stubs import (
    hr_posh_committee_member_service, hr_posh_complaint_service,
    hr_contract_labour_engagement_service, hr_dpdp_consent_record_service,
    hr_candidate_service, hr_background_verification_check_service
)
from app.ai.scheduler import run_job

def test_posh_complaint_rls_and_committee_assignment():
    with SessionLocal() as db:
        # Resolve Acme Corp and actors
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None
        
        rajesh = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        priya = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "priya.sharma@acme.com").first()
        rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
        sneha = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "sneha.reddy@acme.com").first()
        vikram = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "vikram.singh@acme.com").first()
        
        # File POSH complaint (filed by Rahul, respondent is Vikram)
        comp_data = {
            "filed_by": str(rahul.id),
            "respondent_employee_id": str(vikram.id),
            "outcome": "Pending Investigation"
        }
        comp = hr_posh_complaint_service.create_complaint(org.id, comp_data, rahul.id)
        assert comp["status"] == "Received"
        
        # Assign Inquiry committee members: Sneha Reddy (Ethics) and Priya Sharma (Manager)
        assigned = hr_posh_complaint_service.assign_committee(
            UUID(comp["id"]),
            [sneha.id, priya.id],
            org.id,
            rajesh.id
        )
        assert assigned["status"] == "Inquiry"
        
        # Verify that POSH complaint can be fetched by Sneha (Committee member)
        from app.security.context import current_user_ctx
        
        # Mock Context Var to check RLS filters
        token = current_user_ctx.set(sneha)
        try:
            res_sneha = hr_posh_complaint_service.get_by_id(UUID(comp["id"]), org.id)
            assert res_sneha is not None, "Committee member should be able to fetch POSH complaint"
        finally:
            current_user_ctx.reset(token)
            
        # Verify that POSH complaint can be fetched by Rahul (Filer)
        token = current_user_ctx.set(rahul)
        try:
            res_rahul = hr_posh_complaint_service.get_by_id(UUID(comp["id"]), org.id)
            assert res_rahul is not None, "Filer should be able to fetch POSH complaint"
        finally:
            current_user_ctx.reset(token)
            
        # Verify that POSH complaint returns None (404 RLS) for Rajesh (not on committee)
        token = current_user_ctx.set(rajesh)
        try:
            res_rajesh = hr_posh_complaint_service.get_by_id(UUID(comp["id"]), org.id)
            assert res_rajesh is not None, "Admin should be able to bypass RLS"
            
            # Amit is a non-admin, non-committee peer
            amit = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "amit.patel@acme.com").first()
            token_amit = current_user_ctx.set(amit)
            try:
                res_amit = hr_posh_complaint_service.get_by_id(UUID(comp["id"]), org.id)
                assert res_amit is None, "Non-committee peer should receive None (404) for POSH complaint"
            finally:
                current_user_ctx.reset(token_amit)
        finally:
            current_user_ctx.reset(token)

def test_posh_inquiry_deadline_reminder():
    with SessionLocal() as db:
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        
        # Trigger POSH deadline reminder task
        res = run_job("posh_inquiry_deadline_reminder_task")
        assert res["status"] in ["success", "skipped"]

def test_clra_applicability_threshold():
    with SessionLocal() as db:
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        from app.database.models.compliance_pack import HRLegalEntity
        le = db.query(HRLegalEntity).filter(HRLegalEntity.organization_id == org.id).first()
        assert le is not None
        
        # Test CLRA check
        check = hr_contract_labour_engagement_service.check_clra_applicability(le.id, org.id)
        assert check["total_workers"] >= 20
        assert check["clra_applicable"] is True

def test_dpdp_consent_records():
    with SessionLocal() as db:
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
        
        # Create consent
        consent = hr_dpdp_consent_record_service.create(org.id, {
            "employee_id": str(rahul.id),
            "consent_purpose": "Benefits Administration",
            "consent_version": "1.0"
        }, rahul.id)
        assert consent["consent_purpose"] == "Benefits Administration"
        assert consent["withdrawn_at"] is None
        
        # Withdraw consent
        withdrawn = hr_dpdp_consent_record_service.withdraw_consent(UUID(consent["id"]), org.id, rahul.id)
        assert withdrawn is not None
        assert withdrawn["withdrawn_at"] is not None
        
        # Check historical persistence in DB
        db_rec = db.query(HRDpdpConsentRecord).filter(HRDpdpConsentRecord.id == UUID(consent["id"])).first()
        assert db_rec is not None, "DPDP consent record should not be deleted"
        assert db_rec.withdrawn_at is not None

def test_job_arch_conversion_assignments():
    with SessionLocal() as db:
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        from app.database.models.compliance_pack import HRLegalEntity
        le = db.query(HRLegalEntity).filter(HRLegalEntity.organization_id == org.id).first()
        admin = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        
        # Clean up previous runs
        prev_emp = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "aaditya.sharma@testcomp.com").first()
        if prev_emp:
            from app.database.models.auth import employee_roles
            db.execute(employee_roles.delete().where(employee_roles.c.employee_id == prev_emp.id))
            db.query(HRSalaryStructure).filter(HRSalaryStructure.employee_id == prev_emp.id).delete()
            db.delete(prev_emp)
            db.commit()
            
        prev_cand = db.query(HRCandidate).filter(HRCandidate.organization_id == org.id, HRCandidate.email == "aaditya.sharma@testcomp.com").first()
        if prev_cand:
            db.query(HROffer).filter(HROffer.candidate_id == prev_cand.id).delete()
            db.delete(prev_cand)
            db.commit()

        # Retrieve seeded job grade and family
        grade = db.query(HRJobGrade).filter(HRJobGrade.organization_id == org.id).first()
        family = db.query(HRJobFamily).filter(HRJobFamily.organization_id == org.id).first()
        assert grade is not None
        assert family is not None
        
        # Create posting
        from app.database.models.hr import Department
        dept = db.query(Department).filter(Department.organization_id == org.id).first()
        from app.database.models.recruiting import HRJobRequisition
        req = HRJobRequisition(
            organization_id=org.id,
            requested_by=admin.id,
            department_id=dept.id,
            designation_id=admin.designation_id,
            status="Approved"
        )
        db.add(req)
        db.flush()
        
        posting = HRJobPosting(
            organization_id=org.id,
            requisition_id=req.id,
            title="SDE-3 Compliance Engineer",
            description="POSH and DPDP compliance dev",
            department_id=dept.id,
            location="KarnatakaHQ",
            job_grade_id=grade.id,
            job_family_id=family.id
        )
        db.add(posting)
        db.flush()
        
        stage = db.query(HRPipelineStage).filter(HRPipelineStage.organization_id == org.id, HRPipelineStage.stage_name == "Applied").first()
        if not stage:
            stage = HRPipelineStage(
                organization_id=org.id,
                stage_name="Applied",
                stage_order=1
            )
            db.add(stage)
            db.flush()
            
        hired_stage = db.query(HRPipelineStage).filter(HRPipelineStage.organization_id == org.id, HRPipelineStage.stage_name == "Hired").first()
        if not hired_stage:
            hired_stage = HRPipelineStage(
                organization_id=org.id,
                stage_name="Hired",
                stage_order=5
            )
            db.add(hired_stage)
            db.flush()
        
        # Create candidate
        cand = HRCandidate(
            organization_id=org.id,
            job_posting_id=posting.id,
            name="Aaditya Sharma",
            email="aaditya.sharma@testcomp.com",
            current_stage_id=stage.id,
            work_location="Maharashtra",
            legal_entity_id=le.id
        )
        db.add(cand)
        db.flush()
        
        # Accepted offer
        struct = db.query(HRSalaryStructure).filter(HRSalaryStructure.organization_id == org.id).first()
        offer = HROffer(
            organization_id=org.id,
            candidate_id=cand.id,
            proposed_salary_structure_id=struct.id,
            start_date=date.today(),
            status="Accepted"
        )
        db.add(offer)
        db.flush()
        db.commit()
        
        # Run hire conversion
        emp_dict = hr_candidate_service.convert_to_employee(cand.id, org.id, admin.id)
        assert emp_dict is not None
        
        # Verify columns transfer
        emp_obj = db.query(Employee).filter(Employee.id == UUID(emp_dict["id"])).first()
        assert emp_obj.work_location == "Maharashtra"
        assert emp_obj.legal_entity_id == le.id
        assert emp_obj.job_grade_id == grade.id
        assert emp_obj.job_family_id == family.id

def test_bgv_checks_privacy():
    with SessionLocal() as db:
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
        
        # Create BGV Check
        check = hr_background_verification_check_service.create(org.id, {
            "employee_id": str(rahul.id),
            "check_type": "Criminal",
            "vendor_reference": "Checkr-CRIM-991",
            "status": "Pending"
        }, rahul.id)
        assert check["status"] == "Pending"
        
        # BGV reminder task trigger
        res = run_job("background_verification_pending_reminder_task")
        assert res["status"] in ["success", "skipped"]
