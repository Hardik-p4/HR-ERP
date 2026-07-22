import pytest
from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.api.main import app
from app.database.session.session import SessionLocal
from app.database.models.organization import Organization
from app.database.models.hr import Department
from app.database.models.auth import Employee, Role, Permission, role_permissions, employee_roles
from app.database.models.position import HRPosition
from app.database.models.talent import HRGoal, Training, Performance
from app.database.models.succession import HRSuccessionPool, HRSuccessorCandidate, HRSuccessionReview
from app.security.authentication.jwt import create_access_token
from app.ai.scheduler import run_job

client = TestClient(app)


@pytest.fixture
def test_setup():
    with SessionLocal() as db:
        # Create Org A & Org B
        org_a = Organization(name="Succession Org A", subscription_plan="Enterprise")
        org_b = Organization(name="Succession Org B", subscription_plan="Enterprise")
        db.add_all([org_a, org_b])
        db.flush()

        # Roles
        admin_role_a = Role(name="Administrator", organization_id=org_a.id)
        emp_role_a = Role(name="Employee", organization_id=org_a.id)
        admin_role_b = Role(name="Administrator", organization_id=org_b.id)
        db.add_all([admin_role_a, emp_role_a, admin_role_b])
        db.flush()

        # Permissions
        for p_name in ["employee:read", "employee:write"]:
            pa = db.query(Permission).filter(Permission.name == p_name, Permission.organization_id == org_a.id).first()
            if not pa:
                pa = Permission(organization_id=org_a.id, name=p_name)
                db.add(pa)
                db.flush()
            db.execute(role_permissions.insert().values(role_id=admin_role_a.id, permission_id=pa.id, organization_id=org_a.id))

            pb = db.query(Permission).filter(Permission.name == p_name, Permission.organization_id == org_b.id).first()
            if not pb:
                pb = Permission(organization_id=org_b.id, name=p_name)
                db.add(pb)
                db.flush()
            db.execute(role_permissions.insert().values(role_id=admin_role_b.id, permission_id=pb.id, organization_id=org_b.id))

        p_read_a = db.query(Permission).filter(Permission.name == "employee:read", Permission.organization_id == org_a.id).first()
        if p_read_a:
            db.execute(role_permissions.insert().values(role_id=emp_role_a.id, permission_id=p_read_a.id, organization_id=org_a.id))

        db.flush()

        # Depts
        dept_a = Department(organization_id=org_a.id, name="Executive Board")
        dept_b = Department(organization_id=org_b.id, name="Sales")
        db.add_all([dept_a, dept_b])
        db.flush()

        # Admin A
        emp_admin_a = Employee(
            organization_id=org_a.id,
            email="admin_succ_a@test.com",
            password_hash="hash",
            first_name="Admin",
            last_name="OrgA",
            department_id=dept_a.id,
        )
        db.add(emp_admin_a)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=emp_admin_a.id, role_id=admin_role_a.id, organization_id=org_a.id))

        # Dept A Manager set to emp_admin_a
        dept_a.manager_id = emp_admin_a.id

        # Employee A1
        emp_a1 = Employee(
            organization_id=org_a.id,
            email="emp_a1_succ@test.com",
            password_hash="hash",
            first_name="Alice",
            last_name="Successor",
            department_id=dept_a.id,
        )
        db.add(emp_a1)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=emp_a1.id, role_id=emp_role_a.id, organization_id=org_a.id))

        # Employee A2
        emp_a2 = Employee(
            organization_id=org_a.id,
            email="emp_a2_succ@test.com",
            password_hash="hash",
            first_name="Bob",
            last_name="Successor",
            department_id=dept_a.id,
        )
        db.add(emp_a2)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=emp_a2.id, role_id=emp_role_a.id, organization_id=org_a.id))

        # Performance score for emp_a1 (Score 4.5 -> High Performance)
        perf_a1 = Performance(
            organization_id=org_a.id,
            employee_id=emp_a1.id,
            review_date=date.today(),
            score=4.50,
            comments="Outstanding performance",
            status="Finalized"
        )
        db.add(perf_a1)

        # Performance score for emp_a2 (Score 2.5 -> Low Performance)
        perf_a2 = Performance(
            organization_id=org_a.id,
            employee_id=emp_a2.id,
            review_date=date.today(),
            score=2.50,
            comments="Needs improvement",
            status="Finalized"
        )
        db.add(perf_a2)

        # Goal for emp_a1
        goal_a1 = HRGoal(
            organization_id=org_a.id,
            employee_id=emp_a1.id,
            description="Complete Executive Leadership Certification",
            target_metric="100%",
            status="Active"
        )
        db.add(goal_a1)

        # Training for emp_a2
        training_a2 = Training(
            organization_id=org_a.id,
            name="Advanced Management Workshop",
            description="Workshop for high potential leaders",
            start_date=date.today(),
            end_date=date.today() + timedelta(days=30)
        )
        db.add(training_a2)

        # Admin B
        emp_admin_b = Employee(
            organization_id=org_b.id,
            email="admin_succ_b@test.com",
            password_hash="hash",
            first_name="Admin",
            last_name="OrgB",
            department_id=dept_b.id,
        )
        db.add(emp_admin_b)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=emp_admin_b.id, role_id=admin_role_b.id, organization_id=org_b.id))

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
            "goal_a1_id": str(goal_a1.id),
            "training_a2_id": str(training_a2.id),
            "token_admin_a": token_admin_a,
            "token_emp_a1": token_emp_a1,
            "token_admin_b": token_admin_b,
        }


def test_critical_position_and_succession_pool_lifecycle(test_setup):
    headers = {"Authorization": f"Bearer {test_setup['token_admin_a']}"}

    # 1. Create Position A (non-critical by default)
    pos_payload = {
        "title": "Chief Technology Officer",
        "department_id": test_setup["dept_a_id"],
        "cost_center": "EXEC-01",
        "budgeted_headcount": 1
    }
    res = client.post("/api/v1/positions", json=pos_payload, headers=headers)
    assert res.status_code == 201
    pos_id = res.json()["id"]

    # 2. Attempt to create succession pool on non-critical position -> Expect HTTP 400
    pool_payload = {"position_id": pos_id}
    res = client.post("/api/v1/succession/pools", json=pool_payload, headers=headers)
    assert res.status_code == 400
    assert "critical positions" in res.json()["detail"]

    # 3. Toggle position to critical
    res = client.put(f"/api/v1/succession/positions/{pos_id}/critical", json={"is_critical": True}, headers=headers)
    assert res.status_code == 200
    assert res.json()["is_critical"] is True

    # 4. Create succession pool on critical position -> Expect HTTP 201
    res = client.post("/api/v1/succession/pools", json=pool_payload, headers=headers)
    assert res.status_code == 201
    pool_id = res.json()["id"]

    # 5. Add Candidate 1 (Alice: High Perf 4.5 + High Pot -> "Star", Ready Now, linked to Goal)
    cand1_payload = {
        "employee_id": test_setup["emp_a1_id"],
        "readiness_rating": "Ready Now",
        "potential_rating": "High",
        "rationale_notes": "Strong technical leadership",
        "development_plan_type": "Goal",
        "development_plan_reference_id": test_setup["goal_a1_id"]
    }
    res = client.post(f"/api/v1/succession/pools/{pool_id}/candidates", json=cand1_payload, headers=headers)
    assert res.status_code == 201
    assert res.json()["nine_box_cell"] == "Star"
    assert res.json()["development_plan_type"] == "Goal"

    # 6. Add Candidate 2 (Bob: Low Perf 2.5 + High Pot -> "Enigma", Ready in 1-2 Years, linked to Training)
    cand2_payload = {
        "employee_id": test_setup["emp_a2_id"],
        "readiness_rating": "Ready in 1-2 Years",
        "potential_rating": "High",
        "rationale_notes": "High potential but needs skill development",
        "development_plan_type": "Training",
        "development_plan_reference_id": test_setup["training_a2_id"]
    }
    res = client.post(f"/api/v1/succession/pools/{pool_id}/candidates", json=cand2_payload, headers=headers)
    assert res.status_code == 201
    assert res.json()["nine_box_cell"] == "Enigma"
    assert res.json()["development_plan_type"] == "Training"

    # 7. Record a Succession Review
    review_payload = {"changes_summary": "Q3 Annual Talent Calibration Review completed."}
    res = client.post(f"/api/v1/succession/pools/{pool_id}/reviews", json=review_payload, headers=headers)
    assert res.status_code == 201
    assert res.json()["changes_summary"] == review_payload["changes_summary"]

    # 8. Verify last_reviewed_at updated on pool
    res = client.get(f"/api/v1/succession/pools/{pool_id}", headers=headers)
    assert res.status_code == 200
    assert res.json()["last_reviewed_at"] is not None
    assert len(res.json()["candidates"]) == 2


def test_bench_strength_report(test_setup):
    headers = {"Authorization": f"Bearer {test_setup['token_admin_a']}"}

    # Position 1: Critical with 1 "Ready Now" successor
    pos1_res = client.post("/api/v1/positions", json={
        "title": "Chief Financial Officer",
        "department_id": test_setup["dept_a_id"],
        "cost_center": "FIN-01",
        "budgeted_headcount": 1
    }, headers=headers)
    pos1_id = pos1_res.json()["id"]
    client.put(f"/api/v1/succession/positions/{pos1_id}/critical", json={"is_critical": True}, headers=headers)
    pool1_res = client.post("/api/v1/succession/pools", json={"position_id": pos1_id}, headers=headers)
    pool1_id = pool1_res.json()["id"]
    client.post(f"/api/v1/succession/pools/{pool1_id}/candidates", json={
        "employee_id": test_setup["emp_a1_id"],
        "readiness_rating": "Ready Now",
        "potential_rating": "High"
    }, headers=headers)

    # Position 2: Critical with ZERO "Ready Now" successors (at-risk)
    pos2_res = client.post("/api/v1/positions", json={
        "title": "Head of Legal & Compliance",
        "department_id": test_setup["dept_a_id"],
        "cost_center": "LEGAL-01",
        "budgeted_headcount": 1
    }, headers=headers)
    pos2_id = pos2_res.json()["id"]
    client.put(f"/api/v1/succession/positions/{pos2_id}/critical", json={"is_critical": True}, headers=headers)
    pool2_res = client.post("/api/v1/succession/pools", json={"position_id": pos2_id}, headers=headers)
    pool2_id = pool2_res.json()["id"]
    client.post(f"/api/v1/succession/pools/{pool2_id}/candidates", json={
        "employee_id": test_setup["emp_a2_id"],
        "readiness_rating": "Ready in 3+ Years",
        "potential_rating": "Medium"
    }, headers=headers)

    # Fetch Bench Strength Report
    res = client.get("/api/v1/succession/reports/bench-strength", headers=headers)
    assert res.status_code == 200
    report = res.json()
    assert len(report) >= 2

    cfo_entry = next(r for r in report if r["position_id"] == pos1_id)
    assert cfo_entry["ready_now_count"] == 1
    assert cfo_entry["at_risk"] is False

    legal_entry = next(r for r in report if r["position_id"] == pos2_id)
    assert legal_entry["ready_now_count"] == 0
    assert legal_entry["at_risk"] is True


def test_regular_employee_privacy_and_isolation(test_setup):
    headers_admin = {"Authorization": f"Bearer {test_setup['token_admin_a']}"}
    headers_emp = {"Authorization": f"Bearer {test_setup['token_emp_a1']}"}
    headers_b = {"Authorization": f"Bearer {test_setup['token_admin_b']}"}

    # Admin A creates position & pool with emp_a1 as successor candidate
    pos_res = client.post("/api/v1/positions", json={
        "title": "VP of Engineering",
        "department_id": test_setup["dept_a_id"],
        "cost_center": "ENG-01",
        "budgeted_headcount": 1
    }, headers=headers_admin)
    pos_id = pos_res.json()["id"]
    client.put(f"/api/v1/succession/positions/{pos_id}/critical", json={"is_critical": True}, headers=headers_admin)
    pool_res = client.post("/api/v1/succession/pools", json={"position_id": pos_id}, headers=headers_admin)
    pool_id = pool_res.json()["id"]
    client.post(f"/api/v1/succession/pools/{pool_id}/candidates", json={
        "employee_id": test_setup["emp_a1_id"],
        "readiness_rating": "Ready Now",
        "potential_rating": "High"
    }, headers=headers_admin)

    # Regular employee emp_a1 attempts to list pools -> returns empty list (RLS filter sa.false())
    res = client.get("/api/v1/succession/pools", headers=headers_emp)
    assert res.status_code == 200
    assert len(res.json()) == 0

    # Regular employee emp_a1 attempts to view specific pool -> returns 404 Not Found
    res = client.get(f"/api/v1/succession/pools/{pool_id}", headers=headers_emp)
    assert res.status_code == 404

    # Regular employee emp_a1 attempts to view bench strength report -> returns 403 Forbidden
    res = client.get("/api/v1/succession/reports/bench-strength", headers=headers_emp)
    assert res.status_code == 403

    # Org B Admin attempts to view Org A succession pool -> returns 404 Not Found (Cross-tenant isolation)
    res = client.get(f"/api/v1/succession/pools/{pool_id}", headers=headers_b)
    assert res.status_code == 404


def test_stale_review_reminder_job(test_setup):
    with SessionLocal() as db:
        pos = HRPosition(
            organization_id=test_setup["org_a_id"],
            title="Chief Risk Officer",
            department_id=test_setup["dept_a_id"],
            cost_center="RISK-01",
            budgeted_headcount=1,
            is_critical=True
        )
        db.add(pos)
        db.flush()

        pool = HRSuccessionPool(
            organization_id=test_setup["org_a_id"],
            position_id=pos.id,
            last_reviewed_at=datetime.now(timezone.utc) - timedelta(days=400)
        )
        db.add(pool)
        db.commit()

    res = run_job("succession_pool_stale_review_reminder_task")
    assert res["status"] == "success"
    assert res["count"] >= 1
