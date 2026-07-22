import pytest
from datetime import date, timedelta
from decimal import Decimal
from fastapi.testclient import TestClient

from app.api.main import app
from app.database.session.session import SessionLocal
from app.database.models.auth import Employee, Role, Permission
from app.database.models.hr import Department
from app.database.models.organization import Organization
from app.database.models.position import HRPosition, HRPositionAssignment
from app.database.models.compensation_planning import HRCompCycle, HRCompBudgetPool, HRMeritRecommendation
from app.database.models.payroll import HRCompensationRevision
from app.security.authentication.jwt import create_access_token
from app.ai.scheduler import run_job

client = TestClient(app)


@pytest.fixture
def test_setup():
    with SessionLocal() as db:
        # Create Org A
        org_a = Organization(name="Test Org A", subscription_plan="Enterprise")
        db.add(org_a)
        db.flush()

        # Create Org B (for cross-tenant checks)
        org_b = Organization(name="Test Org B", subscription_plan="Enterprise")
        db.add(org_b)
        db.flush()

        # Create Admin Role
        admin_role = db.query(Role).filter(Role.name == "Administrator", Role.organization_id == org_a.id).first()
        if not admin_role:
            admin_role = Role(name="Administrator", organization_id=org_a.id)
            db.add(admin_role)
            db.flush()

        from app.database.models.auth import role_permissions
        for p_name in ["employee:read", "employee:write", "payroll:read", "payroll:write"]:
            p = db.query(Permission).filter(Permission.name == p_name, Permission.organization_id == org_a.id).first()
            if not p:
                p = Permission(organization_id=org_a.id, name=p_name)
                db.add(p)
                db.flush()

            db.execute(
                role_permissions.insert().values(
                    role_id=admin_role.id,
                    permission_id=p.id,
                    organization_id=org_a.id
                )
            )
        # Create Admin Role for Org B
        admin_role_b = Role(name="Administrator", organization_id=org_b.id)
        db.add(admin_role_b)
        db.flush()

        from app.database.models.auth import role_permissions, employee_roles
        for p_name in ["employee:read", "employee:write", "payroll:read", "payroll:write"]:
            p = Permission(organization_id=org_b.id, name=p_name)
            db.add(p)
            db.flush()
            db.execute(
                role_permissions.insert().values(
                    role_id=admin_role_b.id,
                    permission_id=p.id,
                    organization_id=org_b.id
                )
            )

        # Create Employee Role for Org A
        emp_role_a = Role(name="Employee", organization_id=org_a.id)
        db.add(emp_role_a)
        db.flush()
        p_read_a = db.query(Permission).filter(Permission.name == "employee:read", Permission.organization_id == org_a.id).first()
        if p_read_a:
            db.execute(
                role_permissions.insert().values(
                    role_id=emp_role_a.id,
                    permission_id=p_read_a.id,
                    organization_id=org_a.id
                )
            )

        # Create Dept A
        dept_a = Department(organization_id=org_a.id, name="Engineering")
        db.add(dept_a)
        db.flush()

        # Create Admin Employee A
        emp_admin_a = Employee(
            organization_id=org_a.id,
            email="admin_a@test.com",
            password_hash="hash",
            first_name="Admin",
            last_name="OrgA",
            department_id=dept_a.id,
        )
        db.add(emp_admin_a)
        db.flush()

        db.execute(
            employee_roles.insert().values(
                employee_id=emp_admin_a.id,
                role_id=admin_role.id,
                organization_id=org_a.id
            )
        )

        # Create Regular Employee A1
        emp_a1 = Employee(
            organization_id=org_a.id,
            email="emp_a1@test.com",
            password_hash="hash",
            first_name="Alice",
            last_name="Worker",
            department_id=dept_a.id,
        )
        db.add(emp_a1)
        db.flush()
        db.execute(
            employee_roles.insert().values(
                employee_id=emp_a1.id,
                role_id=emp_role_a.id,
                organization_id=org_a.id
            )
        )

        # Create Regular Employee A2
        emp_a2 = Employee(
            organization_id=org_a.id,
            email="emp_a2@test.com",
            password_hash="hash",
            first_name="Bob",
            last_name="Worker",
            department_id=dept_a.id,
        )
        db.add(emp_a2)

        # Create Org B Admin
        dept_b = Department(organization_id=org_b.id, name="Sales")
        db.add(dept_b)
        db.flush()
        emp_admin_b = Employee(
            organization_id=org_b.id,
            email="admin_b@test.com",
            password_hash="hash",
            first_name="Admin",
            last_name="OrgB",
            department_id=dept_b.id,
        )
        db.add(emp_admin_b)
        db.flush()
        db.execute(
            employee_roles.insert().values(
                employee_id=emp_admin_b.id,
                role_id=admin_role_b.id,
                organization_id=org_b.id
            )
        )

        db.commit()

        token_admin_a = create_access_token({"sub": str(emp_admin_a.id), "org_id": str(org_a.id)})
        token_emp_a1 = create_access_token({"sub": str(emp_a1.id), "org_id": str(org_a.id)})
        token_admin_b = create_access_token({"sub": str(emp_admin_b.id), "org_id": str(org_b.id)})

        return {
            "org_a_id": str(org_a.id),
            "org_b_id": str(org_b.id),
            "dept_a_id": str(dept_a.id),
            "admin_a_id": str(emp_admin_a.id),
            "emp_a1_id": str(emp_a1.id),
            "emp_a2_id": str(emp_a2.id),
            "token_admin_a": token_admin_a,
            "token_emp_a1": token_emp_a1,
            "token_admin_b": token_admin_b,
        }


def test_position_lifecycle_and_assignment(test_setup):
    headers = {"Authorization": f"Bearer {test_setup['token_admin_a']}"}

    # 1. Create Position
    payload = {
        "title": "Senior Backend Engineer",
        "department_id": test_setup["dept_a_id"],
        "cost_center": "CC-101",
        "budgeted_headcount": 1
    }
    res = client.post("/api/v1/positions", json=payload, headers=headers)
    assert res.status_code == 201
    pos_data = res.json()
    pos_id = pos_data["id"]
    assert pos_data["status"] == "Open"

    # 2. Assign Employee A1 -> Status becomes Filled
    assign_payload = {"employee_id": test_setup["emp_a1_id"]}
    res = client.post(f"/api/v1/positions/{pos_id}/assignments", json=assign_payload, headers=headers)
    assert res.status_code == 200
    assignment_1 = res.json()
    assert assignment_1["assigned_to"] is None

    res = client.get(f"/api/v1/positions/{pos_id}", headers=headers)
    assert res.json()["status"] == "Filled"

    # 3. Vacate position -> Status becomes Open
    res = client.post(f"/api/v1/positions/{pos_id}/vacate", headers=headers)
    assert res.status_code == 200

    res = client.get(f"/api/v1/positions/{pos_id}", headers=headers)
    assert res.json()["status"] == "Open"

    # 4. Assign Employee A2 -> Status becomes Filled again
    assign_payload_2 = {"employee_id": test_setup["emp_a2_id"]}
    res = client.post(f"/api/v1/positions/{pos_id}/assignments", json=assign_payload_2, headers=headers)
    assert res.status_code == 200

    res = client.get(f"/api/v1/positions/{pos_id}/assignments", headers=headers)
    assignments = res.json()
    assert len(assignments) == 2
    # Verify assignment history order and active state
    active_assignments = [a for a in assignments if a["assigned_to"] is None]
    assert len(active_assignments) == 1
    assert active_assignments[0]["employee_id"] == test_setup["emp_a2_id"]


def test_compensation_planning_cycle_and_budget_enforcement(test_setup):
    headers = {"Authorization": f"Bearer {test_setup['token_admin_a']}"}

    # 1. Create Comp Cycle
    cycle_payload = {
        "cycle_name": "2026 Annual Merit Cycle",
        "period": "2026-H1",
        "effective_date": str(date.today() + timedelta(days=30)),
        "status": "Open"
    }
    res = client.post("/api/v1/compensation/cycles", json=cycle_payload, headers=headers)
    assert res.status_code == 201
    cycle_id = res.json()["id"]

    # 2. Create Budget Pool ($10,000 total)
    pool_payload = {
        "comp_cycle_id": cycle_id,
        "scope_type": "Department",
        "scope_reference_id": test_setup["dept_a_id"],
        "total_budget_amount": "10000.00",
        "currency": "USD"
    }
    res = client.post("/api/v1/compensation/budget-pools", json=pool_payload, headers=headers)
    assert res.status_code == 201
    pool_id = res.json()["id"]

    # 3. Submit Merit Recommendation 1 ($6,000) for Emp A1
    rec1_payload = {
        "comp_cycle_id": cycle_id,
        "budget_pool_id": pool_id,
        "employee_id": test_setup["emp_a1_id"],
        "recommended_increase_amount": "6000.00",
        "justification": "Exceeded performance targets"
    }
    res = client.post("/api/v1/compensation/merit-recommendations", json=rec1_payload, headers=headers)
    assert res.status_code == 201
    rec1_id = res.json()["id"]

    # 4. Submit Merit Recommendation 2 ($5,000) for Emp A2
    rec2_payload = {
        "comp_cycle_id": cycle_id,
        "budget_pool_id": pool_id,
        "employee_id": test_setup["emp_a2_id"],
        "recommended_increase_amount": "5000.00",
        "justification": "Solid contribution"
    }
    res = client.post("/api/v1/compensation/merit-recommendations", json=rec2_payload, headers=headers)
    assert res.status_code == 201
    rec2_id = res.json()["id"]

    # 5. Approve Rec 1 ($6,000) -> Pool allocated becomes $6,000, HRCompensationRevision created
    res = client.post(f"/api/v1/compensation/merit-recommendations/{rec1_id}/approve", headers=headers)
    assert res.status_code == 200
    approved_rec1 = res.json()
    assert approved_rec1["status"] == "Approved"
    assert approved_rec1["compensation_revision_id"] is not None

    res = client.get(f"/api/v1/compensation/budget-pools/{pool_id}/remaining", headers=headers)
    pool_info = res.json()
    assert pool_info["allocated_amount"] == 6000.0
    assert pool_info["remaining_budget"] == 4000.0

    # 6. Attempt to approve Rec 2 ($5,000) -> Blocked because $6,000 + $5,000 > $10,000
    res = client.post(f"/api/v1/compensation/merit-recommendations/{rec2_id}/approve", headers=headers)
    assert res.status_code == 400
    assert "exceeds total budget" in res.json()["detail"]

    # 7. Reject Rec 2
    res = client.post(f"/api/v1/compensation/merit-recommendations/{rec2_id}/reject", headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "Rejected"


def test_cross_tenant_isolation(test_setup):
    headers_a = {"Authorization": f"Bearer {test_setup['token_admin_a']}"}
    headers_b = {"Authorization": f"Bearer {test_setup['token_admin_b']}"}

    # Org A creates position
    pos_payload = {
        "title": "Org A Confidential Position",
        "department_id": test_setup["dept_a_id"],
        "cost_center": "CC-999",
        "budgeted_headcount": 1
    }
    res = client.post("/api/v1/positions", json=pos_payload, headers=headers_a)
    pos_id = res.json()["id"]

    # Org B attempts to view Org A position -> HTTP 404
    res = client.get(f"/api/v1/positions/{pos_id}", headers=headers_b)
    assert res.status_code == 404


def test_regular_employee_merit_privacy(test_setup):
    headers_admin = {"Authorization": f"Bearer {test_setup['token_admin_a']}"}
    headers_emp = {"Authorization": f"Bearer {test_setup['token_emp_a1']}"}

    cycle_payload = {
        "cycle_name": "Private Merit Cycle",
        "period": "2026-H2",
        "effective_date": str(date.today() + timedelta(days=60)),
    }
    res = client.post("/api/v1/compensation/cycles", json=cycle_payload, headers=headers_admin)
    cycle_id = res.json()["id"]

    pool_payload = {
        "comp_cycle_id": cycle_id,
        "scope_type": "Organization",
        "total_budget_amount": "50000.00"
    }
    res = client.post("/api/v1/compensation/budget-pools", json=pool_payload, headers=headers_admin)
    pool_id = res.json()["id"]

    rec_payload = {
        "comp_cycle_id": cycle_id,
        "budget_pool_id": pool_id,
        "employee_id": test_setup["emp_a1_id"],
        "recommended_increase_amount": "3000.00"
    }
    client.post("/api/v1/compensation/merit-recommendations", json=rec_payload, headers=headers_admin)

    # Regular employee queries recommendations -> returns empty list
    res = client.get("/api/v1/compensation/merit-recommendations", headers=headers_emp)
    assert res.status_code == 200
    assert len(res.json()) == 0


def test_scheduler_comp_cycle_reminder_task():
    res = run_job("comp_cycle_pending_recommendations_reminder_task")
    assert res["status"] in ["success", "skipped"]
