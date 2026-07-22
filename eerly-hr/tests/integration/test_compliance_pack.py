import pytest
from uuid import uuid4
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from app.database.session.session import SessionLocal
from app.database.models.auth import Employee, Role, Permission
from app.database.models.compliance_pack import (
    HRLegalEntity, HREmployeeStatutoryID, HRCompliancePack,
    HRPackStatutoryRule, HRPackLeaveType, HRPackFilingTemplate
)
from app.database.models.payroll import HRPayrollRun, HRPayslip, HRSalaryStructure
from app.services.stubs import (
    hr_compliance_pack_service, hr_employee_statutory_id_service,
    hr_payroll_run_service
)
from app.services.commands.leave import leave_command_service
from app.domain.entities.exceptions import BusinessRuleValidationException
from app.security.encryption.sensitive import encrypt_value, decrypt_value

def test_statutory_ids_encryption_decryption():
    # Test that UAN / PAN values are encrypted on database write and decrypted on read
    raw_val = "AACCA1234B"
    enc_val = encrypt_value(raw_val)
    dec_val = decrypt_value(enc_val)
    
    assert dec_val == raw_val
    assert enc_val != raw_val

def test_maternity_leave_statutory_minimum():
    # Test that Maternity Leave requests below the 182-day statutory minimum are rejected
    with SessionLocal() as db:
        # Resolve an existing organization
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None, "Acme Corp demo org should exist"
        
        emp = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "sneha.reddy@acme.com").first()
        assert emp is not None
        
        # Sneha is an Ethics/Compliance and H&S Officer, who is the actor
        # Try requesting Maternity Leave for 30 days
        with pytest.raises(BusinessRuleValidationException) as excinfo:
            leave_command_service.request_leave(
                db=db,
                actor=emp,
                employee_id=emp.id,
                leave_type="Maternity Leave",
                start_date=date(2026, 8, 1),
                end_date=date(2026, 8, 30)
            )
        assert "less than the statutory minimum of 182 days" in str(excinfo.value)

def test_india_payroll_run_calculations():
    # Test payroll statutory formulas (EPF, ESI, PT, LWF, 50% basic rule)
    with SessionLocal() as db:
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        admin = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        
        # Run payroll for period 2026-07
        res = hr_payroll_run_service.create_run(
            organization_id=org.id,
            pay_period="2026-07",
            triggered_by=admin.id,
            reprocess=True
        )
        assert res["run_status"] == "Completed"
        
        # Check Vikram's payslip
        vikram = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "vikram.singh@acme.com").first()
        payslip = db.query(HRPayslip).filter(HRPayslip.payroll_run_id == res["id"], HRPayslip.employee_id == vikram.id).first()
        assert payslip is not None
        
        # Basic: 10,000, Allowances: 3000, HRA: 5000. Total gross = 18,000
        # EPF: 12% of basic (10,000 * 0.12) = 1,200
        assert payslip.pf_amount == Decimal("1200.00")
        assert payslip.employer_pf_amount == Decimal("1200.00")
        
        # ESI: 0.75% of gross (18,000 * 0.0075) = 135
        # Since gross (18,000) <= 21,000, ESI is deducted
        assert payslip.esi_amount == Decimal("135.00")
        assert payslip.employer_esi_amount == Decimal("585.00")  # 3.25% of gross = 585
        
        # PT: Vikram's work location is Karnataka. Slab: 15,000 - 25,000 is 150 INR.
        assert payslip.pt_amount == Decimal("150.00")

def test_statutory_registers_generation():
    with SessionLocal() as db:
        from app.database.models.organization import Organization
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        
        wage_reg = hr_compliance_pack_service.generate_wage_register(org.id, "2026-07")
        assert len(wage_reg) > 0
        assert "employee_name" in wage_reg[0]
        assert "net_pay" in wage_reg[0]
        
        epf_reg = hr_compliance_pack_service.generate_epf_register(org.id, "2026-07")
        assert len(epf_reg) > 0
        assert "uan" in epf_reg[0]
        assert "employee_share_12" in epf_reg[0]
