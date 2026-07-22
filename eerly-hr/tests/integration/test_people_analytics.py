import pytest
from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.api.main import app
from app.database.session.session import SessionLocal
from app.database.models.organization import Organization
from app.database.models.hr import Department
from app.database.models.auth import Employee, Role, Permission, role_permissions, employee_roles
from app.database.models.position import HRPosition
from app.database.models.compensation_planning import HRCompCycle, HRCompBudgetPool
from app.database.models.succession import HRSuccessionPool, HRSuccessorCandidate
from app.database.models.payroll import HRSalaryStructure
from app.database.models.onboarding_offboarding import HROffboardingInstance, HROffboardingTemplate
from app.database.models.employee_relations import HRComplianceObligation, HRComplianceCompletion
from app.database.models.compliance_pack import HRLegalEntity
from app.database.models.talent_lifecycle_compliance import HRJobGrade
from app.security.authentication.jwt import create_access_token

client = TestClient(app)


@pytest.fixture
def analytics_setup():
    with SessionLocal() as db:
        # Create Org A & Org B
        org_a = Organization(name="Analytics Org A", subscription_plan="Enterprise")
        org_b = Organization(name="Analytics Org B", subscription_plan="Enterprise")
        db.add_all([org_a, org_b])
        db.flush()

        # Roles
        admin_role_a = Role(name="Administrator", organization_id=org_a.id)
        emp_role_a = Role(name="Employee", organization_id=org_a.id)
        admin_role_b = Role(name="Administrator", organization_id=org_b.id)
        db.add_all([admin_role_a, emp_role_a, admin_role_b])
        db.flush()

        # Permissions
        for p_name in ["analytics:read", "employee:read", "employee:write"]:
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

        # Entities
        le_a = HRLegalEntity(organization_id=org_a.id, entity_name="Org A Tech Inc", country_code="US", registered_address="100 Tech Way")
        jg_a = HRJobGrade(organization_id=org_a.id, grade_name="Grade 5 - Lead", grade_level=5)
        dept_a = Department(organization_id=org_a.id, name="Engineering")
        db.add_all([le_a, jg_a, dept_a])
        db.flush()

        # Employees
        admin_a = Employee(
            organization_id=org_a.id,
            email="admin_analytics_a@test.com",
            password_hash="hash",
            first_name="Admin",
            last_name="Analytics",
            department_id=dept_a.id,
            job_grade_id=jg_a.id,
            legal_entity_id=le_a.id,
            country_code="US"
        )
        emp1_a = Employee(
            organization_id=org_a.id,
            email="emp1_analytics_a@test.com",
            password_hash="hash",
            first_name="Edward",
            last_name="Dev",
            department_id=dept_a.id,
            job_grade_id=jg_a.id,
            legal_entity_id=le_a.id,
            country_code="US"
        )
        db.add_all([admin_a, emp1_a])
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=admin_a.id, role_id=admin_role_a.id, organization_id=org_a.id))
        db.execute(employee_roles.insert().values(employee_id=emp1_a.id, role_id=emp_role_a.id, organization_id=org_a.id))

        # Salary Structure
        sal1 = HRSalaryStructure(
            organization_id=org_a.id,
            employee_id=emp1_a.id,
            effective_date=date.today() - timedelta(days=60),
            basic=120000.00,
            hra=30000.00,
            allowances=10000.00
        )
        db.add(sal1)

        # Positions (1 Filled, 1 Open/Vacant)
        pos1 = HRPosition(
            organization_id=org_a.id,
            title="Senior Staff Engineer",
            department_id=dept_a.id,
            legal_entity_id=le_a.id,
            cost_center="ENG-01",
            budgeted_headcount=2,
            status="Filled",
            is_critical=True
        )
        pos2 = HRPosition(
            organization_id=org_a.id,
            title="Principal Architect",
            department_id=dept_a.id,
            legal_entity_id=le_a.id,
            cost_center="ENG-02",
            budgeted_headcount=1,
            status="Open",
            is_critical=True
        )
        db.add_all([pos1, pos2])
        db.flush()

        # Succession Pool on pos1 (with 1 Ready Now)
        pool1 = HRSuccessionPool(organization_id=org_a.id, position_id=pos1.id)
        db.add(pool1)
        db.flush()
        cand1 = HRSuccessorCandidate(
            organization_id=org_a.id,
            pool_id=pool1.id,
            employee_id=emp1_a.id,
            readiness_rating="Ready Now",
            potential_rating="High"
        )
        db.add(cand1)

        # Succession Pool on pos2 (with 0 Ready Now -> At Risk)
        pool2 = HRSuccessionPool(organization_id=org_a.id, position_id=pos2.id)
        db.add(pool2)

        # Comp Budget Pool
        cycle = HRCompCycle(organization_id=org_a.id, cycle_name="2026 Annual Merit", period="2026", status="Open", effective_date=date.today())
        db.add(cycle)
        db.flush()
        budget_pool = HRCompBudgetPool(organization_id=org_a.id, comp_cycle_id=cycle.id, scope_type="Department", scope_reference_id=dept_a.id, total_budget_amount=50000.00, allocated_amount=20000.00)
        db.add(budget_pool)

        # Offboarding Template & Instance
        tmpl = HROffboardingTemplate(organization_id=org_a.id, name="Standard Offboarding Template")
        db.add(tmpl)
        db.flush()
        offboard = HROffboardingInstance(
            organization_id=org_a.id,
            employee_id=emp1_a.id,
            template_id=tmpl.id,
            status="Completed",
            last_working_day=date.today(),
            reason="Voluntary Resignation for Better Opportunity"
        )
        db.add(offboard)

        # Compliance Obligation & Completion
        ob = HRComplianceObligation(organization_id=org_a.id, country_code="US", obligation_name="Annual Equal Employment Opportunity Filing", recurrence_rule="Annual", next_due_date=date.today() + timedelta(days=30))
        db.add(ob)
        db.flush()
        comp = HRComplianceCompletion(organization_id=org_a.id, obligation_id=ob.id, period_covered="2026", completed_by=admin_a.id)
        db.add(comp)

        # Org B Admin
        admin_b = Employee(
            organization_id=org_b.id,
            email="admin_analytics_b@test.com",
            password_hash="hash",
            first_name="Admin",
            last_name="OrgB"
        )
        db.add(admin_b)
        db.flush()
        db.execute(employee_roles.insert().values(employee_id=admin_b.id, role_id=admin_role_b.id, organization_id=org_b.id))

        db.commit()

        token_admin_a = create_access_token({"sub": str(admin_a.id), "org_id": str(org_a.id)})
        token_admin_b = create_access_token({"sub": str(admin_b.id), "org_id": str(org_b.id)})

        return {
            "org_a_id": str(org_a.id),
            "org_b_id": str(org_b.id),
            "token_admin_a": token_admin_a,
            "token_admin_b": token_admin_b,
        }


def test_headcount_analytics(analytics_setup):
    headers = {"Authorization": f"Bearer {analytics_setup['token_admin_a']}"}
    res = client.get("/api/v1/analytics/headcount", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["total_active_headcount"] == 2
    assert data["budgeted_headcount_total"] == 3
    assert data["filled_positions_count"] == 1
    assert data["vacant_positions_count"] == 1
    assert "Engineering" in data["headcount_by_department"]
    assert "Grade 5 - Lead" in data["headcount_by_job_grade"]


def test_turnover_analytics(analytics_setup):
    headers = {"Authorization": f"Bearer {analytics_setup['token_admin_a']}"}
    res = client.get("/api/v1/analytics/turnover", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["voluntary_exits"] == 1
    assert data["total_exits"] >= 1
    assert data["turnover_rate_pct"] > 0
    assert "Engineering" in data["attrition_by_department"]


def test_succession_rollup(analytics_setup):
    headers = {"Authorization": f"Bearer {analytics_setup['token_admin_a']}"}
    res = client.get("/api/v1/analytics/succession-rollup", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["total_critical_positions"] == 2
    assert data["positions_with_ready_now_successors"] == 1
    assert data["critical_positions_at_risk_count"] == 1
    assert data["critical_positions_at_risk_pct"] == 50.0


def test_compensation_analytics(analytics_setup):
    headers = {"Authorization": f"Bearer {analytics_setup['token_admin_a']}"}
    res = client.get("/api/v1/analytics/compensation", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "Engineering" in data["pay_distribution_by_department"]
    dept_stats = data["pay_distribution_by_department"]["Engineering"]
    assert dept_stats["sample_size"] >= 1
    assert dept_stats["mean"] > 0

    comp_summary = data["comp_cycle_budget_summary"]
    assert comp_summary["total_allocated_budget"] == 50000.00
    assert comp_summary["total_used_amount"] == 20000.00
    assert comp_summary["budget_utilization_pct"] == 40.0


def test_dei_governance_report_shell(analytics_setup):
    headers = {"Authorization": f"Bearer {analytics_setup['token_admin_a']}"}
    res = client.get("/api/v1/analytics/dei", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["status"] == "no_data_collected"
    assert "Governance and legal consent framework required" in data["message"]
    assert data["demographic_attributes_collected"] == []
    assert data["pay_equity_by_demographic"] is None


def test_cross_tenant_isolation(analytics_setup):
    headers_b = {"Authorization": f"Bearer {analytics_setup['token_admin_b']}"}
    res = client.get("/api/v1/analytics/headcount", headers=headers_b)
    assert res.status_code == 200
    data = res.json()
    assert data["total_active_headcount"] == 1  # Only Admin B
    assert data["budgeted_headcount_total"] == 0
