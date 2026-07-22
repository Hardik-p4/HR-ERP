import pytest
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID
from app.database.session.session import SessionLocal
from app.database.models.auth import Employee, Role
from app.database.models.organization import Organization
from app.database.models.payroll import HRPayrollRun, HRPayslip
from app.database.models.scale_features import (
    HRSalaryAdvanceRequest,
    HREmployeeLoan,
    HRWorkforceTransfer,
    HRAlumniRecord,
    HRInternalOpportunity,
    HRMarketplaceMatch,
)
from app.database.models.onboarding_offboarding import HROffboardingInstance, HROffboardingInstanceTask
from app.services.stubs import (
    hr_payroll_run_service,
    hr_workforce_transfer_service,
    hr_alumni_record_service,
    hr_marketplace_match_service,
    hr_offboarding_instance_service,
    hr_salary_advance_request_service,
    hr_employee_loan_service,
    hr_internal_opportunity_service,
)
from app.database.models.operation import AuditLog
from app.utils.query import QueryParams

def test_salary_advance_and_loan_deductions():
    with SessionLocal() as db:
        # Load a seeded employee with a salary structure
        emp = db.query(Employee).filter(Employee.email == "rahul.mehta@acme.com").first()
        assert emp is not None
        org_id = emp.organization_id
        admin = db.query(Employee).filter(Employee.email == "rajesh.kumar@acme.com").first()
        assert admin is not None
        assert org_id is not None

        # Delete any pre-existing loans or advances to isolate tests
        db.query(HRSalaryAdvanceRequest).filter(HRSalaryAdvanceRequest.employee_id == emp.id).delete()
        db.query(HREmployeeLoan).filter(HREmployeeLoan.employee_id == emp.id).delete()
        db.commit()

        # Create salary advance request
        adv_data = {
            "employee_id": str(emp.id),
            "requested_amount": 1500.0,
            "reason": "medical emergency",
            "status": "Disbursed",
            "recovery_plan": {"total_cycles": 3, "deducted_cycles": 0, "amount_per_cycle": 500.0}
        }
        adv = hr_salary_advance_request_service.create(org_id, adv_data, admin.id)
        
        # Create employee loan
        loan_data = {
            "employee_id": str(emp.id),
            "loan_amount": 5000.0,
            "interest_rate": 0.0,
            "tenure_months": 10,
            "outstanding_balance": 5000.0,
            "repayment_schedule": {"total_installments": 10, "paid_installments": 0, "installment_amount": 500.0}
        }
        loan = hr_employee_loan_service.create(org_id, loan_data, admin.id)

        # Create salary structure for employee
        from app.database.models.payroll import HRSalaryStructure
        struct = db.query(HRSalaryStructure).filter(
            HRSalaryStructure.employee_id == emp.id,
            HRSalaryStructure.is_deleted == False
        ).first()
        if not struct:
            struct = HRSalaryStructure(
                organization_id=org_id,
                employee_id=emp.id,
                effective_date=date(2026, 7, 1),
                basic=Decimal("5000.00"),
                hra=Decimal("2000.00"),
                allowances=Decimal("1000.00")
            )
            db.add(struct)
            db.commit()

        # Trigger a payroll run for Acme Corp for "2026-07"
        payroll_run = hr_payroll_run_service.create_run(org_id, "2026-07", admin.id, reprocess=True)
        
        # Verify that advance request plan and loan repayment outstanding balances were updated
        db.expire_all()
        fresh_adv = db.query(HRSalaryAdvanceRequest).filter(HRSalaryAdvanceRequest.id == UUID(adv["id"])).first()
        assert fresh_adv is not None
        assert fresh_adv.recovery_plan["deducted_cycles"] == 1
        
        fresh_loan = db.query(HREmployeeLoan).filter(HREmployeeLoan.id == UUID(loan["id"])).first()
        assert fresh_loan is not None
        assert fresh_loan.outstanding_balance == Decimal("4500.00")
        assert fresh_loan.repayment_schedule["paid_installments"] == 1

        # Check payslip deductions
        payslip = db.query(HRPayslip).filter(
            HRPayslip.payroll_run_id == UUID(payroll_run["id"]),
            HRPayslip.employee_id == emp.id
        ).first()
        
        assert payslip is not None
        # Deductions should include basic PT, PF, ESI, plus advance recovery (500) + loan repayment (500)
        assert payslip.garnishments_amount == Decimal("1000.00")
        assert payslip.total_deductions >= Decimal("1000.00")


def test_bulk_workforce_transfer_audit_logs():
    with SessionLocal() as db:
        # Load 3 Acme Corp employees
        employees = db.query(Employee).filter(
            Employee.organization_id == Employee.organization_id,
            Employee.email.in_(["rahul.mehta@acme.com", "sneha.reddy@acme.com", "vikram.singh@acme.com"])
        ).all()
        assert len(employees) >= 3
        
        admin = db.query(Employee).filter(Employee.email == "rajesh.kumar@acme.com").first()
        assert admin is not None
        org_id = admin.organization_id
        assert org_id is not None
        
        # We'll transfer them to the same legal entity for test purposes (just verifying the bulk action)
        target_legal_entity_id = employees[0].legal_entity_id
        assert target_legal_entity_id is not None
        
        payload = {
            "employee_ids": [str(e.id) for e in employees],
            "to_legal_entity_id": str(target_legal_entity_id),
            "transfer_date": "2026-07-20",
            "transfer_type": "Bulk Restructuring"
        }
        
        # Clear previous audits to isolate count
        db.query(AuditLog).filter(
            AuditLog.action == "WORKFORCE_TRANSFER",
            AuditLog.organization_id == org_id
        ).delete()
        db.commit()

        results = hr_workforce_transfer_service.bulk_transfer(org_id, payload, admin.id)
        assert len(results) == len(employees)

        # Confirm audit logs contains individual log entries
        audits = db.query(AuditLog).filter(
            AuditLog.action == "WORKFORCE_TRANSFER",
            AuditLog.organization_id == org_id
        ).all()
        
        assert len(audits) == len(employees)
        for audit in audits:
            assert audit.entity_name == "HRWorkforceTransfer"
            assert audit.actor_id == admin.id


def test_alumni_creation_on_offboarding_and_rehire_check():
    with SessionLocal() as db:
        admin = db.query(Employee).filter(Employee.email == "rajesh.kumar@acme.com").first()
        assert admin is not None
        org_id = admin.organization_id
        assert org_id is not None

        # Clean existing alumni for rahul
        rahul = db.query(Employee).filter(Employee.email == "rahul.mehta@acme.com").first()
        assert rahul is not None
        db.query(HRAlumniRecord).filter(HRAlumniRecord.former_employee_reference == rahul.id).delete()
        db.commit()

        # Create offboarding template
        from app.database.models.onboarding_offboarding import HROffboardingTemplate, HROffboardingTemplateTask
        tmpl = HROffboardingTemplate(organization_id=org_id, name="Exit Process")
        db.add(tmpl)
        db.flush()
        
        task_def = HROffboardingTemplateTask(
            organization_id=org_id,
            template_id=tmpl.id,
            task_name="Return Assets",
            task_owner_role="HR",
            is_required=True
        )
        db.add(task_def)
        db.flush()

        # Create offboarding instance
        inst = HROffboardingInstance(
            organization_id=org_id,
            template_id=tmpl.id,
            employee_id=rahul.id,
            status="In Progress",
            initiated_at=datetime.now(timezone.utc),
            last_working_day=date.today(),
            reason="Resignation"
        )
        db.add(inst)
        db.flush()

        inst_task = HROffboardingInstanceTask(
            organization_id=org_id,
            instance_id=inst.id,
            task_name="Return Assets",
            task_owner_role="HR",
            is_required=True,
            status="Pending"
        )
        db.add(inst_task)
        db.commit()

        # Complete offboarding task
        hr_offboarding_instance_service.update_task(
            instance_id=inst.id,
            task_id=inst_task.id,
            organization_id=org_id,
            data={"status": "Complete"},
            actor_id=admin.id
        )

        db.expire_all()
        # Verify rahul's status changed to Offboarded
        assert rahul.employment_status == "Offboarded"
        assert not rahul.is_active

        # Verify alumni record was automatically created
        alumni = db.query(HRAlumniRecord).filter(HRAlumniRecord.former_employee_reference == rahul.id).first()
        assert alumni is not None
        assert alumni.rehire_eligible

        # Verify rehire check endpoint returns True
        rehire_res = hr_alumni_record_service.rehire_check(org_id, rahul.email)
        assert rehire_res["exists"]
        assert rehire_res["rehire_eligible"]


def test_marketplace_opportunity_matching():
    with SessionLocal() as db:
        admin = db.query(Employee).filter(Employee.email == "rajesh.kumar@acme.com").first()
        assert admin is not None
        org_id = admin.organization_id
        assert org_id is not None
        
        # Ensure opportunity & matches are clean
        db.query(HRMarketplaceMatch).filter(HRMarketplaceMatch.organization_id == org_id).delete()
        db.query(HRInternalOpportunity).filter(HRInternalOpportunity.organization_id == org_id).delete()
        db.commit()

        # Create an opportunity requiring Python & FastAPI
        rahul_emp = db.query(Employee).filter(Employee.email == "rahul.mehta@acme.com").first()
        assert rahul_emp is not None
        dept = rahul_emp.department
        assert dept is not None
        opp_data = {
            "title": "Backend AI Developer",
            "type": "Project",
            "department_id": str(dept.id),
            "required_skills": ["Python", "FastAPI"],
            "status": "Open"
        }
        opp = hr_internal_opportunity_service.create(org_id, opp_data, admin.id)

        # Seed employee skills
        from app.database.models.talent_lifecycle_compliance import HREmployeeSkill, HRSkill
        emp = db.query(Employee).filter(Employee.email == "rahul.mehta@acme.com").first()
        assert emp is not None
        
        # Clear existing skills
        db.query(HREmployeeSkill).filter(HREmployeeSkill.employee_id == emp.id).delete()
        
        # Add matching skill Python
        skill_python = db.query(HRSkill).filter(HRSkill.skill_name == "Python").first()
        if not skill_python:
            skill_python = HRSkill(organization_id=org_id, skill_name="Python", category="Technical")
            db.add(skill_python)
            db.flush()
        assert skill_python is not None
        
        emp_skill = HREmployeeSkill(
            organization_id=org_id,
            employee_id=emp.id,
            skill_id=skill_python.id,
            proficiency_level="Expert"
        )
        db.add(emp_skill)
        db.commit()

        # Query marketplace matches
        matches = hr_marketplace_match_service.get_matches_for_employee(org_id, emp.id)
        assert len(matches) > 0
        
        # राहुल only has 1 of the 2 required skills (Python), match score should be 0.5
        emp_match = next(m for m in matches if m["opportunity_id"] == opp["id"])
        assert emp_match["match_score"] == 0.5


def test_cross_tenant_isolation_scale_features():
    with SessionLocal() as db:
        # Load Acme Corp admin and Globex Corp admin
        acme_admin = db.query(Employee).filter(Employee.email == "rajesh.kumar@acme.com").first()
        assert acme_admin is not None
        globex_admin = db.query(Employee).filter(Employee.email == "sanjay.patel@globex.com").first()
        assert globex_admin is not None
        
        acme_org_id = acme_admin.organization_id
        assert acme_org_id is not None
        globex_org_id = globex_admin.organization_id
        assert globex_org_id is not None
        
        # Try to query Acme opportunities using Globex admin context
        # In a real environment, this goes through security RLS. Let's call the list method with globex context
        globex_opps = hr_internal_opportunity_service.list(globex_org_id, QueryParams(limit=100))
        
        # Opportunities returned should not contain any from Acme Corp
        for opp in globex_opps.get("items", []):
            assert UUID(opp["organization_id"]) == globex_org_id
            assert UUID(opp["organization_id"]) != acme_org_id
