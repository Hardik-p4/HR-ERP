import pytest
from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.api.main import app
from app.database.session.session import SessionLocal
from app.database.models.organization import Organization
from app.database.models.hr import Department
from app.database.models.auth import Employee, Role, Permission, role_permissions, employee_roles
from app.database.models.lms import HRCourse, HRCourseEnrollment, HRCertification, HREmployeeCertification
from app.database.models.analytics_engagement_extensions import HRBenefitPlan, HRBenefitEnrollment, HRBenefitLifeEvent
from app.database.models.talent_lifecycle_compliance import HRSkill, HREmployeeSkill
from app.security.authentication.jwt import create_access_token
from app.ai.scheduler import run_job

client = TestClient(app)


@pytest.fixture
def lms_benefits_setup():
    with SessionLocal() as db:
        # Create Org A & Org B
        org_a = Organization(name="LMS Org A", subscription_plan="Enterprise")
        org_b = Organization(name="LMS Org B", subscription_plan="Enterprise")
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

        db.flush()

        dept_a = Department(organization_id=org_a.id, name="Compliance & Tech")
        db.add(dept_a)
        db.flush()

        # Admin A
        admin_a = Employee(
            organization_id=org_a.id,
            email="admin_lms_a@test.com",
            password_hash="hash",
            first_name="Admin",
            last_name="LMS",
            department_id=dept_a.id
        )
        # Emp A
        emp_a = Employee(
            organization_id=org_a.id,
            email="emp_lms_a@test.com",
            password_hash="hash",
            first_name="Learner",
            last_name="One",
            department_id=dept_a.id
        )
        db.add_all([admin_a, emp_a])
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=admin_a.id, role_id=admin_role_a.id, organization_id=org_a.id))
        db.execute(employee_roles.insert().values(employee_id=emp_a.id, role_id=emp_role_a.id, organization_id=org_a.id))

        # Skill for LMS linkage
        skill = HRSkill(organization_id=org_a.id, skill_name="Cybersecurity Fundamentals", category="Technical")
        db.add(skill)

        # Benefit Plan A (Open enrollment ended yesterday)
        plan_closed = HRBenefitPlan(
            organization_id=org_a.id,
            plan_name="2026 Executive Medical Plan",
            plan_type="Health",
            plan_year="2026",
            open_enrollment_start=date.today() - timedelta(days=30),
            open_enrollment_end=date.today() - timedelta(days=1),
            status="Active"
        )
        db.add(plan_closed)

        # Admin B
        admin_b = Employee(
            organization_id=org_b.id,
            email="admin_lms_b@test.com",
            password_hash="hash",
            first_name="Admin",
            last_name="OrgB"
        )
        db.add(admin_b)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=admin_b.id, role_id=admin_role_b.id, organization_id=org_b.id))

        db.commit()

        token_admin_a = create_access_token({"sub": str(admin_a.id), "org_id": str(org_a.id)})
        token_emp_a = create_access_token({"sub": str(emp_a.id), "org_id": str(org_a.id)})
        token_admin_b = create_access_token({"sub": str(admin_b.id), "org_id": str(org_b.id)})

        return {
            "org_a_id": str(org_a.id),
            "org_b_id": str(org_b.id),
            "admin_a_id": str(admin_a.id),
            "emp_a_id": str(emp_a.id),
            "skill_id": str(skill.id),
            "plan_closed_id": str(plan_closed.id),
            "token_admin_a": token_admin_a,
            "token_emp_a": token_emp_a,
            "token_admin_b": token_admin_b,
        }


def test_mandatory_course_due_and_overdue(lms_benefits_setup):
    headers = {"Authorization": f"Bearer {lms_benefits_setup['token_admin_a']}"}

    # 1. Create mandatory course
    course_res = client.post("/api/v1/lms/courses", json={
        "title": "Mandatory Information Security Policy",
        "category": "Compliance",
        "duration": "2 Hours",
        "is_mandatory": True,
        "delivery_mode": "E-Learning",
        "skill_id": lms_benefits_setup["skill_id"]
    }, headers=headers)
    assert course_res.status_code == 201
    course_id = course_res.json()["id"]

    # 2. Enroll emp_a with past due date
    past_due = (date.today() - timedelta(days=5)).isoformat()
    enroll_res = client.post(f"/api/v1/lms/courses/{course_id}/enroll", json={
        "employee_id": lms_benefits_setup["emp_a_id"],
        "due_date": past_due
    }, headers=headers)
    assert enroll_res.status_code == 201

    # 3. Run mandatory_training_overdue_reminder_task scheduler job
    job_res = run_job("mandatory_training_overdue_reminder_task")
    assert job_res["status"] == "success"
    assert job_res["count"] >= 1

    # 4. Check mandatory compliance report
    rep_res = client.get("/api/v1/lms/reports/mandatory-compliance", headers=headers)
    assert rep_res.status_code == 200
    report = rep_res.json()
    course_entry = next(r for r in report if r["course_id"] == course_id)
    assert course_entry["overdue_count"] == 1
    assert course_entry["completed_count"] == 0


def test_course_completion_and_skills_auto_update(lms_benefits_setup):
    headers = {"Authorization": f"Bearer {lms_benefits_setup['token_admin_a']}"}

    course_res = client.post("/api/v1/lms/courses", json={
        "title": "Advanced Threat Protection",
        "category": "Security",
        "duration": "4 Hours",
        "is_mandatory": False,
        "skill_id": lms_benefits_setup["skill_id"]
    }, headers=headers)
    course_id = course_res.json()["id"]

    enroll_res = client.post(f"/api/v1/lms/courses/{course_id}/enroll", json={
        "employee_id": lms_benefits_setup["emp_a_id"]
    }, headers=headers)
    enrollment_id = enroll_res.json()["id"]

    # Complete course
    comp_res = client.post(f"/api/v1/lms/enrollments/{enrollment_id}/complete", headers=headers)
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "Completed"

    # Verify skill updated
    with SessionLocal() as db:
        emp_skill = db.query(HREmployeeSkill).filter(
            HREmployeeSkill.employee_id == lms_benefits_setup["emp_a_id"],
            HREmployeeSkill.skill_id == lms_benefits_setup["skill_id"]
        ).first()
        assert emp_skill is not None
        assert emp_skill.proficiency_level == "Proficient"


def test_certification_expiry_and_renewal(lms_benefits_setup):
    headers = {"Authorization": f"Bearer {lms_benefits_setup['token_admin_a']}"}

    cert_res = client.post("/api/v1/lms/certifications", json={
        "certification_name": "Certified Ethical Hacker (CEH)",
        "issuing_body": "EC-Council",
        "validity_period_months": 1
    }, headers=headers)
    assert cert_res.status_code == 201
    cert_id = cert_res.json()["id"]

    # Issue cert starting 25 days ago (expires in 5 days -> within 30-day window)
    issued_date = (date.today() - timedelta(days=25)).isoformat()
    issue_res = client.post("/api/v1/lms/employee-certifications", json={
        "employee_id": lms_benefits_setup["emp_a_id"],
        "certification_id": cert_id,
        "issued_at": issued_date
    }, headers=headers)
    assert issue_res.status_code == 201
    emp_cert_id = issue_res.json()["id"]

    # Run certification_expiry_check_task job
    job_res = run_job("certification_expiry_check_task")
    assert job_res["status"] == "success"

    # Verify status changed to Renewal Due
    with SessionLocal() as db:
        ec = db.query(HREmployeeCertification).filter(HREmployeeCertification.id == emp_cert_id).first()
        assert ec.status == "Renewal Due"

    # Renew certification
    renew_res = client.put(f"/api/v1/lms/employee-certifications/{emp_cert_id}/renew", headers=headers)
    assert renew_res.status_code == 200
    assert renew_res.json()["status"] == "Active"


def test_benefit_enrollment_window_validation_and_life_event(lms_benefits_setup):
    headers = {"Authorization": f"Bearer {lms_benefits_setup['token_admin_a']}"}

    # 1. Attempt to enroll outside open enrollment window (plan_closed_id) -> Expect HTTP 400
    enroll_payload = {
        "employee_id": lms_benefits_setup["emp_a_id"],
        "plan_id": lms_benefits_setup["plan_closed_id"],
        "dependents": [{"name": "Spouse One", "relation": "Spouse"}]
    }
    res = client.post("/api/v1/benefits/enroll", json=enroll_payload, headers=headers)
    assert res.status_code == 400
    assert "outside of an active open enrollment window" in res.json()["detail"]

    # 2. Report Life Event (Marriage)
    life_event_payload = {
        "employee_id": lms_benefits_setup["emp_a_id"],
        "event_type": "Marriage",
        "event_date": date.today().isoformat()
    }
    res = client.post("/api/v1/benefits/life-events", json=life_event_payload, headers=headers)
    assert res.status_code == 201
    assert res.json()["status"] == "Approved"

    # 3. Attempt enrollment again within life event special window -> Expect HTTP 200 Success!
    res = client.post("/api/v1/benefits/enroll", json=enroll_payload, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "Enrolled"
    assert res.json()["triggered_by"] == "Life Event"


def test_cross_tenant_isolation(lms_benefits_setup):
    headers_b = {"Authorization": f"Bearer {lms_benefits_setup['token_admin_b']}"}

    # Org B Admin attempts to query Org A courses -> returns empty list
    res = client.get("/api/v1/lms/courses", headers=headers_b)
    assert res.status_code == 200
    assert len(res.json()) == 0
