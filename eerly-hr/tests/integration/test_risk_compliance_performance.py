import pytest
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal
from app.database.session.session import SessionLocal
from app.database.models.auth import Employee
from app.database.models.organization import Organization
from app.database.models.loa import HRLoaCase, HRLoaExtension, HRLoaDocumentation
from app.database.models.employee_relations import HRDisciplinaryAction, HRComplianceObligation
from app.database.models.talent import HRPIP, HRGoal
from app.services.stubs import (
    hr_loa_case_service,
    hr_loa_documentation_service,
    hr_loa_extension_service,
    hr_compliance_obligation_service
)
from app.services.workflows.background_jobs import background_workflows
from app.security.context import current_user_ctx

def test_loa_case_rls_and_masking():
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None

        # Fetch employees
        rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
        assert rahul is not None
        priya = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "priya.sharma@acme.com").first()
        assert priya is not None
        sneha = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "sneha.reddy@acme.com").first()
        assert sneha is not None

        # Fetch the seeded HRLoaCase (specifically the Extended Medical case linked to rehab)
        case = db.query(HRLoaCase).filter(
            HRLoaCase.organization_id == org.id,
            HRLoaCase.employee_id == rahul.id,
            HRLoaCase.loa_type == "Extended Medical"
        ).first()
        assert case is not None

        # Ensure sneha has the Health & Safety Officer role
        from app.database.models.auth import Role, employee_roles
        hs_role = db.query(Role).filter(Role.organization_id == org.id, Role.name == "Health & Safety Officer").first()
        if hs_role and hs_role not in sneha.roles:
            db.execute(employee_roles.insert().values(
                employee_id=sneha.id,
                role_id=hs_role.id,
                organization_id=org.id
            ))
            db.commit()

        # 1. H&S Officer access: full details
        current_user_ctx.set(sneha)
        res_hs = hr_loa_case_service.get_by_id(case.id, org.id)
        assert res_hs is not None
        assert res_hs["loa_type"] == "Extended Medical"
        assert res_hs["linked_rehab_case_id"] is not None

        # 2. Subject employee access: full details
        current_user_ctx.set(rahul)
        res_sub = hr_loa_case_service.get_by_id(case.id, org.id)
        assert res_sub is not None
        assert res_sub["loa_type"] == "Extended Medical"

        # 3. Manager access: masked details
        current_user_ctx.set(priya)
        res_mgr = hr_loa_case_service.get_by_id(case.id, org.id)
        assert res_mgr is not None
        assert res_mgr["loa_type"] == "[MASKED]"
        assert res_mgr["linked_rehab_case_id"] is None

        # 4. Manager documentation access: denied (returns empty list)
        from app.utils.query import QueryParams
        docs_mgr = hr_loa_documentation_service.list(org.id, QueryParams())
        # Verify that none of the documents belonging to rahul are returned to the manager
        filtered_docs = [d for d in docs_mgr["items"] if d["loa_case_id"] == str(case.id)]
        assert len(filtered_docs) == 0

def test_maternity_statutory_minimum():
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None
        rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
        assert rahul is not None
        sneha = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "sneha.reddy@acme.com").first()
        assert sneha is not None
        
        # Get sneha's routine leave of type Maternity
        from app.database.models.hr import Leave
        leave = db.query(Leave).filter(Leave.organization_id == org.id, Leave.employee_id == rahul.id, Leave.leave_type == "Maternity").first()
        if not leave:
            leave = Leave(
                organization_id=org.id,
                employee_id=rahul.id,
                leave_type="Maternity",
                start_date=date(2026, 8, 1),
                end_date=date(2026, 12, 31),
                status="Approved"
            )
            db.add(leave)
            db.commit()

        leave_obj = db.query(Leave).filter(Leave.organization_id == org.id, Leave.employee_id == rahul.id, Leave.leave_type == "Maternity").first()
        assert leave_obj is not None

        # Ensure sneha has the Health & Safety Officer role
        from app.database.models.auth import Role, employee_roles
        hs_role = db.query(Role).filter(Role.organization_id == org.id, Role.name == "Health & Safety Officer").first()
        if hs_role and hs_role not in sneha.roles:
            db.execute(employee_roles.insert().values(
                employee_id=sneha.id,
                role_id=hs_role.id,
                organization_id=org.id
            ))
            db.commit()

        current_user_ctx.set(sneha)
        
        # 1. Invalid duration (< 182 days) LOA Case creation
        with pytest.raises(ValueError) as excinfo:
            hr_loa_case_service.create_loa_case(org.id, {
                "employee_id": str(rahul.id),
                "loa_type": "Statutory-Protected",
                "start_date": "2026-08-01",
                "expected_end_date": "2026-09-30", # ~60 days
                "status": "Requested",
                "leave_id": str(leave_obj.id)
            }, sneha.id)
        assert "must satisfy the 182-day statutory minimum" in str(excinfo.value)

        # 2. Valid duration (>= 182 days) LOA Case creation
        valid_case = hr_loa_case_service.create_loa_case(org.id, {
            "employee_id": str(rahul.id),
            "loa_type": "Statutory-Protected",
            "start_date": "2026-08-01",
            "expected_end_date": "2027-02-15", # ~198 days
            "status": "Requested",
            "leave_id": str(leave_obj.id)
        }, sneha.id)
        assert valid_case is not None

def test_pip_disciplinary_action_link():
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None
        rahul = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rahul.mehta@acme.com").first()
        assert rahul is not None
        
        action = db.query(HRDisciplinaryAction).filter(
            HRDisciplinaryAction.organization_id == org.id,
            HRDisciplinaryAction.employee_id == rahul.id
        ).first()
        assert action is not None
        assert action.pip_id is not None
        
        pip = db.query(HRPIP).filter(HRPIP.id == action.pip_id).first()
        assert pip is not None

def test_pack_driven_obligations_population():
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None
        admin = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        assert admin is not None
        
        current_user_ctx.set(admin)
        from app.utils.query import QueryParams
        # Fetching list automatically triggers sync of templates to obligations
        res = hr_compliance_obligation_service.list(org.id, QueryParams())
        assert res["total"] > 0
        
        # Verify that India compliance template filings exist in the compliance obligations
        obligation_names = [ob["obligation_name"] for ob in res["items"]]
        assert "Form 24Q" in obligation_names
        assert "ECR" in obligation_names
        assert "Form 16" in obligation_names

def test_loa_extension_reminder_task():
    from app.database.models.loa import HRLoaCase
    from app.database.models.auth import Employee, Role, employee_roles
    from datetime import timedelta
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.name == "Acme Corp").first()
        assert org is not None
        admin = db.query(Employee).filter(Employee.organization_id == org.id, Employee.email == "rajesh.kumar@acme.com").first()
        assert admin is not None
        
        # Set expected_end_date of the seeded LOA case to within 3 days from now
        case = db.query(HRLoaCase).filter(HRLoaCase.organization_id == org.id).first()
        assert case is not None
        case.expected_end_date = date.today() + date.resolution * 3
        db.add(case)
        db.commit()

        # Run task
        today = date.today()
        seven_days_later = today + timedelta(days=7)
        
        hs_officers = db.query(Employee).join(employee_roles).join(Role).filter(
            Role.organization_id == org.id,
            Role.name.in_(["Administrator", "Health & Safety Officer"]),
            Employee.is_deleted == False
        ).all()
        print("DEBUG: HS Officers:", [h.email for h in hs_officers])
        
        loa_cases = db.query(HRLoaCase).filter(
            HRLoaCase.organization_id == org.id,
            HRLoaCase.status.in_(["Active", "Requested", "Approved"]),
            HRLoaCase.expected_end_date <= seven_days_later,
            HRLoaCase.expected_end_date >= today,
            HRLoaCase.is_deleted == False
        ).all()
        print("DEBUG: LOA cases count:", len(loa_cases))
        if len(loa_cases) > 0:
            print("DEBUG: LOA case status:", loa_cases[0].status, "expected_end_date:", loa_cases[0].expected_end_date)
        
        from app.database.models.operation import Notification
        db.query(Notification).filter(Notification.title == "LOA Extension Reminder").delete()
        db.commit()

        notif_count = background_workflows.loa_extension_reminder(db, org.id, None)
        assert notif_count > 0

        # Check if notifications were successfully dispatched to the admin
        from app.database.models.operation import Notification
        notif = db.query(Notification).filter(
            Notification.organization_id == org.id,
            Notification.employee_id == admin.id,
            Notification.title == "LOA Extension Reminder"
        ).first()
        assert notif is not None
