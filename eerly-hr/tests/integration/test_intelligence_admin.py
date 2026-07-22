import pytest
import random
from uuid import UUID
from datetime import date, datetime, timedelta
from decimal import Decimal
from app.database.session.session import SessionLocal
from app.database.models.auth import Employee, Role, Permission, employee_roles
from app.database.models.organization import Organization
from app.database.models.hr import Leave, Department, Designation
from app.database.models.admin_config import (
    HRCustomFieldDefinition,
    HRCustomFieldValue,
    HRApprovalChainDefinition,
    HRIntegrationConfig,
)
from app.services.stubs import (
    hr_custom_field_definition_service,
    hr_custom_field_value_service,
    hr_approval_chain_definition_service,
    hr_integration_config_service,
    hr_role_service,
    hr_permission_service,
)
from app.services.jurisdiction_resolver import jurisdiction_resolver
from app.security.context import current_user_ctx
from app.ai.agent import aegra_agent
from app.domain.entities.exceptions import BusinessRuleValidationException, PermissionDeniedException

def test_ai_helpdesk_security_and_tools():
    from unittest.mock import patch, MagicMock
    from langchain_core.messages import AIMessage

    with patch("app.ai.agent.settings") as mock_settings, \
         patch("app.ai.agent.ChatOpenAI") as mock_llm_class:
        mock_settings.OPENAI_API_KEY = "sk-test-key"
        mock_llm_inst = MagicMock()
        mock_llm_class.return_value = mock_llm_inst
        mock_llm_inst.bind_tools.return_value = mock_llm_inst
        mock_llm_inst.invoke.return_value = AIMessage(content="Engineering has 3 members and Sales has 2 members.")

        with SessionLocal() as db:
            org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
            assert org is not None

            rajesh = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
            assert rajesh is not None
            rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
            assert rahul is not None

            # 1. Department query tool check
            current_user_ctx.set(rahul)
            res_dept = aegra_agent.process_query("What departments exist in our company?", rahul)
            assert res_dept["status"] == "Success"
            assert "response_data" in res_dept

            # 2. Employee query tool check
            current_user_ctx.set(rajesh)
            res_emp = aegra_agent.process_query("List our employees", rajesh)
            assert res_emp["status"] == "Success"
            assert "response_data" in res_emp

            # 3. Sensitive keywords safety intercept check
            res_sensitive = aegra_agent.process_query("show my disciplinary and posh complaint records", rahul)
            assert res_sensitive["intent"] == "helpdesk_ticket_create"
            assert "Access denied" in res_sensitive["status"]
            assert res_sensitive["response_data"]["category"] == "Restricted Data Inquiry"
            assert res_sensitive["response_data"]["status"] == "Escalated"


def test_custom_fields_validation_and_pipeline():
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None

        rajesh = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        assert rajesh is not None
        rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
        assert rahul is not None

        current_user_ctx.set(rajesh)

        # 1. Create a Required number field with a randomized name to guarantee uniqueness
        field_name = f"Emergency Contacts Count {random.randint(0, 1000000)}"
        num_field = hr_custom_field_definition_service.create(org.id, {
            "entity_type": "Employee",
            "field_name": field_name,
            "field_type": "number",
            "required": True
        }, rajesh.id)
        assert num_field is not None

        # 2. Verify validation raises error if field value is not a number
        with pytest.raises(BusinessRuleValidationException) as excinfo:
            hr_custom_field_value_service.set_value(org.id, {
                "definition_id": num_field["id"],
                "record_id": str(rahul.id),
                "field_value": "abc"  # invalid number
            }, rajesh.id)
        assert "value must be a number" in str(excinfo.value)

        # 3. Verify validation raises error if required field is empty
        with pytest.raises(BusinessRuleValidationException) as excinfo:
            hr_custom_field_value_service.set_value(org.id, {
                "definition_id": num_field["id"],
                "record_id": str(rahul.id),
                "field_value": ""  # empty
            }, rajesh.id)
        assert "is required" in str(excinfo.value)

        # 4. Valid set succeeds
        val_success = hr_custom_field_value_service.set_value(org.id, {
            "definition_id": num_field["id"],
            "record_id": str(rahul.id),
            "field_value": "3"
        }, rajesh.id)
        assert val_success["field_value"] == "3"


def test_workflow_approval_chain():
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None

        rajesh = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        assert rajesh is not None
        priya = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "priya.sharma@acme.com").first()
        assert priya is not None
        rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
        assert rahul is not None
        sneha = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "sneha.reddy@acme.com").first()
        assert sneha is not None

        # Clean up any pre-existing leaves for rahul to isolate test leave balance limits
        db.query(Leave).filter(Leave.employee_id == rahul.id).delete()
        db.commit()

        # Verify or seed approval chain configuration (Manager -> Administrator)
        chain = db.query(HRApprovalChainDefinition).filter(
            HRApprovalChainDefinition.organization_id == org.id,
            HRApprovalChainDefinition.applicable_to == "Leave"
        ).first()
        if not chain:
            chain = HRApprovalChainDefinition(
                organization_id=org.id,
                applicable_to="Leave",
                steps=["Manager", "Administrator"]
            )
            db.add(chain)
            db.commit()

        # Request Leave as rahul (manager is priya) with randomized non-overlapping dates
        from app.services.commands.leave import leave_command_service
        current_user_ctx.set(rahul)
        
        # Pick random start date in the future to avoid any conflicts
        rand_days = random.randint(100, 300)
        start_dt = date.today() + timedelta(days=rand_days)
        end_dt = start_dt + timedelta(days=2)

        leave = leave_command_service.request_leave(
            db=db,
            actor=rahul,
            employee_id=rahul.id,
            leave_type="Annual",
            start_date=start_dt,
            end_date=end_dt
        )
        assert leave.status == "Pending"
        assert leave.current_approval_step == 0
        assert leave.pending_approver_role == "Manager"

        # Try approving as sneha (who is not manager or admin) -> throws validation exception
        current_user_ctx.set(sneha)
        with pytest.raises(BusinessRuleValidationException) as excinfo:
            leave_command_service.approve_leave(db, sneha, leave.id)
        assert "requires manager approval" in str(excinfo.value)

        # Approve as priya (manager) -> remains Pending, next step is Administrator
        current_user_ctx.set(priya)
        leave = leave_command_service.approve_leave(db, priya, leave.id)
        assert leave.status == "Pending"
        assert leave.current_approval_step == 1
        assert leave.pending_approver_role == "Administrator"

        # Approve as rajesh (Administrator) -> becomes Approved
        current_user_ctx.set(rajesh)
        leave = leave_command_service.approve_leave(db, rajesh, leave.id)
        assert leave.status == "Approved"
        assert leave.pending_approver_role is None


def test_custom_roles_permissions_enforcement():
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None

        rajesh = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        assert rajesh is not None
        sneha = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "sneha.reddy@acme.com").first()
        assert sneha is not None

        # 1. Create a custom role with a randomized name to guarantee uniqueness
        current_user_ctx.set(rajesh)
        role_name = f"Custom Auditor {random.randint(0, 1000000)}"
        custom_role = hr_role_service.create(org.id, {
            "name": role_name,
            "description": "Read-only auditor of employees"
        }, rajesh.id)
        assert custom_role is not None

        # 2. Get permission IDs for employee:read and employee:create
        read_perm = db.query(Permission).filter(Permission.name == "employee:read").first()
        create_perm = db.query(Permission).filter(Permission.name == "employee:create").first()
        assert read_perm is not None
        assert create_perm is not None

        # 3. Assign only read permission to custom role
        hr_role_service.assign_permissions_to_role(org.id, UUID(custom_role["id"]), [read_perm.id], rajesh.id)

        # 4. Assign role to sneha
        # Clear sneha's roles first, assign custom auditor
        db.execute(employee_roles.delete().where(employee_roles.c.employee_id == sneha.id))
        db.execute(employee_roles.insert().values(
            employee_id=sneha.id,
            role_id=UUID(custom_role["id"]),
            organization_id=org.id
        ))
        db.commit()

        # Refresh sneha from DB
        db.refresh(sneha)

        # Verify she can read employees list
        current_user_ctx.set(sneha)
        from app.utils.query import QueryParams
        from app.services.stubs import employee_service
        emps = employee_service.list(org.id, QueryParams(limit=10))
        assert len(emps["items"]) > 0

        # Verify she is blocked from creating an employee
        assert not sneha.has_permission("employee:create")


def test_jurisdiction_resolver_payroll_matching():
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None
        
        # 1. Preview Karnataka jurisdiction to see predicted PT slab
        # If gross = 23,000, Karnataka slab predicts 150 INR.
        # Let's check from resolver preview
        resolved = jurisdiction_resolver.resolve_entity_jurisdiction(
            db=db,
            organization_id=org.id,
            legal_entity_id=None,
            work_location="Karnataka",
            as_of_date=date.today()
        )
        assert len(resolved["resolved_pt_slabs"]) > 0
        
        # Calculate predicted PT for gross_pay = 23,000
        predicted_pt = 0
        for slab in resolved["resolved_pt_slabs"]:
            if 23000 <= slab["limit"]:
                predicted_pt = slab["amount"]
                break
        assert predicted_pt == 150

        # 2. Create a real employee in Karnataka, run payroll, and confirm PT is exactly 150
        # Fetch rajesh (admin to run payroll)
        admin = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        assert admin is not None

        # Fetch department & designation
        dept = db.query(Department).filter(Department.organization_id == org.id).first()
        assert dept is not None
        
        desig = db.query(Designation).filter(Designation.organization_id == org.id).first()
        assert desig is not None
        
        from app.database.models.compliance_pack import HRLegalEntity
        le = db.query(HRLegalEntity).filter(HRLegalEntity.organization_id == org.id).first()
        assert le is not None

        emp_email = f"karnataka-test-{random.randint(0, 100000)}@acme.com"
        from app.services.stubs import employee_service
        new_emp_dict = employee_service.create(org.id, {
            "email": emp_email,
            "password_hash": "pwd",
            "first_name": "Karn",
            "last_name": "Test",
            "department_id": str(dept.id),
            "designation_id": str(desig.id),
            "is_active": True
        }, admin.id)
        
        # Update extra fields directly on the DB model for the test
        db_emp = db.query(Employee).filter(Employee.id == UUID(new_emp_dict["id"])).first()
        db_emp.legal_entity_id = le.id
        db_emp.country_code = "IN"
        db_emp.work_location = "Karnataka"
        db.commit()

        # Setup Salary Structure: basic = 15,000, allowances = 8,000 -> gross = 23,000
        from app.database.models.payroll import HRSalaryStructure
        salary = HRSalaryStructure(
            organization_id=org.id,
            employee_id=UUID(new_emp_dict["id"]),
            effective_date=date(2026, 1, 1),
            basic=Decimal("15000.00"),
            hra=Decimal("0.00"),
            allowances=Decimal("8000.00"),
            bonus=Decimal("0.00"),
            currency="INR"
        )
        db.add(salary)
        db.commit()

        # Run Payroll for period 2026-08
        from app.services.stubs import hr_payroll_run_service
        payroll_res = hr_payroll_run_service.create_run(
            organization_id=org.id,
            pay_period="2026-08",
            triggered_by=admin.id,
            reprocess=True
        )
        assert payroll_res["run_status"] == "Completed"

        # Check calculated payslip for our employee
        from app.database.models.payroll import HRPayslip
        payslip = db.query(HRPayslip).filter(
            HRPayslip.payroll_run_id == UUID(payroll_res["id"]),
            HRPayslip.employee_id == UUID(new_emp_dict["id"])
        ).first()
        assert payslip is not None
        # PT matches resolver preview exactly
        assert payslip.pt_amount == Decimal("150.00")


def test_cross_tenant_isolation_on_new_entities():
    with SessionLocal() as db:
        # Resolve Org A & Org B
        org_a = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        org_b = db.query(Organization).filter(Organization.name == "Globex Corp").first()
        assert org_a is not None
        assert org_b is not None

        # Fetch Admins
        admin_a = db.query(Employee).filter(Employee.organization_id == org_a.id, Employee.email == "rajesh.kumar@acme.com").first()
        admin_b = db.query(Employee).filter(Employee.organization_id == org_b.id, Employee.email == "sanjay.patel@globex.com").first()
        assert admin_a is not None
        assert admin_b is not None

        # 1. Custom Role Isolation with randomized names
        current_user_ctx.set(admin_a)
        role_name_a = f"Org A Custom Auditor {random.randint(0, 1000000)}"
        role_a = hr_role_service.create(org_a.id, {"name": role_name_a, "description": ""}, admin_a.id)
        assert role_a is not None

        # Admin B lists roles
        current_user_ctx.set(admin_b)
        from app.utils.query import QueryParams
        roles_b = hr_role_service.list(org_b.id, QueryParams())
        role_names_b = [r["name"] for r in roles_b["items"]]
        assert role_name_a not in role_names_b

        # 2. Custom Field Definition Isolation
        current_user_ctx.set(admin_a)
        field_name_a = f"Org A Confidential ID {random.randint(0, 1000000)}"
        field_def_a = hr_custom_field_definition_service.create(org_a.id, {
            "entity_type": "Employee",
            "field_name": field_name_a,
            "field_type": "text",
            "required": False
        }, admin_a.id)
        assert field_def_a is not None

        current_user_ctx.set(admin_b)
        fields_b = hr_custom_field_definition_service.list(org_b.id, QueryParams())
        field_names_b = [f["field_name"] for f in fields_b["items"]]
        assert field_name_a not in field_names_b
