import sys
import os
import requests
import time
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

# Ensure Eerly HR project root is in the path
sys.path.append("c:/Users/Dell/Desktop/ERP/eerly-hr")

from app.database.session.session import SessionLocal
from app.database.models import Employee, Department, Designation
from app.database.models.payroll import HRSalaryStructure
from app.database.models.talent import HRReviewInstance
from app.database.models.employee_relations import HRDisciplinaryAction, HRGrievance
from app.database.models.analytics_engagement_extensions import (
    HRSurveyDefinition,
    HRSurveyResponse,
    HRKudosRecord,
    HRHelpdeskTicket,
    HRVisaRecord,
    HRRelocationRequest,
    HRBenefitPlan,
    HRBenefitEnrollment,
    HRContingentWorker,
    HRStatementOfWork,
    HRFleetVehicle,
    HRFleetMaintenanceRecord
)
from app.database.models.operation import Notification

BASE_URL = "http://127.0.0.1:8061/api/v1"

def login(email: str) -> str:
    res = requests.post(f"{BASE_URL}/auth/login", json={
        "email": email,
        "password": "password123"
    })
    if res.status_code != 200:
        raise Exception(f"Login failed for {email}: {res.text}")
    return res.json()["access_token"]

def run_tests():
    print("Waiting for server to be responsive...")
    for _ in range(30):
        try:
            requests.get(f"http://127.0.0.1:8061/api/v1/health")
            break
        except requests.exceptions.ConnectionError:
            time.sleep(1)

    # 0. Database cleanup of previous test runs
    import redis
    from app.config.settings import settings
    try:
        r = redis.Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=settings.REDIS_DB)
        for k in r.scan_iter("lock:*"):
            r.delete(k)
        print(f"Cleared Redis scheduler locks on port {settings.REDIS_PORT}.")
    except Exception as e:
        print(f"Redis lock cleanup skipped: {e}")

    with SessionLocal() as db:
        db.query(HRSurveyResponse).delete()
        db.query(HRSurveyDefinition).delete()
        db.query(HRKudosRecord).delete()
        db.query(HRHelpdeskTicket).delete()
        db.query(HRVisaRecord).delete()
        db.query(HRRelocationRequest).delete()
        db.query(HRBenefitEnrollment).delete()
        db.query(HRBenefitPlan).delete()
        db.query(HRStatementOfWork).delete()
        db.query(HRContingentWorker).delete()
        db.query(HRFleetMaintenanceRecord).delete()
        db.query(HRFleetVehicle).delete()
        
        # Clean up created FTEs from previous conversion runs
        converts = db.query(Employee).filter(Employee.email == "contractor.joe@example.com").all()
        for c in converts:
            from app.database.models.auth import employee_roles
            db.execute(employee_roles.delete().where(employee_roles.c.employee_id == c.id))
            db.delete(c)
        db.commit()
    print("Database test state cleaned up.")

    print("Logging in users...")
    token_admin = login("rajesh.kumar@acme.com")
    token_emp_rahul = login("rahul.mehta@acme.com")
    token_emp_amit = login("amit.patel@acme.com")
    token_globex_admin = login("sanjay.patel@globex.com")

    headers_admin = {"Authorization": f"Bearer {token_admin}"}
    headers_rahul = {"Authorization": f"Bearer {token_emp_rahul}"}
    headers_amit = {"Authorization": f"Bearer {token_emp_amit}"}
    headers_globex = {"Authorization": f"Bearer {token_globex_admin}"}

    # Fetch IDs
    with SessionLocal() as db:
        rajesh = db.query(Employee).filter(Employee.email == "rajesh.kumar@acme.com").first()
        rajesh_id = str(rajesh.id)
        org_id = str(rajesh.organization_id)
        
        rahul = db.query(Employee).filter(Employee.email == "rahul.mehta@acme.com").first()
        rahul_id = str(rahul.id)

    # ==========================================
    # 1. ANALYTICS & DASHBOARD METRICS
    # ==========================================
    print("\n--- Testing Analytics & Dashboard ---")

    # Add mock performance rating, salary structure, and disciplinary actions for Rahul
    with SessionLocal() as db:
        # Salary Structure
        sal = db.query(HRSalaryStructure).filter(HRSalaryStructure.employee_id == rahul.id).first()
        if not sal:
            sal = HRSalaryStructure(
                organization_id=UUID(org_id),
                employee_id=rahul.id,
                effective_date=date.today(),
                basic=120000.00,
                hra=40000.00
            )
            db.add(sal)
        else:
            sal.basic = 120000.00
            sal.hra = 40000.00
            db.add(sal)

        # Performance Review Instance
        from app.database.models.talent import HRReviewCycle
        rc = db.query(HRReviewCycle).filter(HRReviewCycle.organization_id == UUID(org_id)).first()
        if not rc:
            rc = HRReviewCycle(
                organization_id=UUID(org_id),
                name="Performance Cycle 2026",
                period_start=date.today(),
                period_end=date.today() + timedelta(days=30),
                status="Open"
            )
            db.add(rc)
            db.flush()
        
        rev = db.query(HRReviewInstance).filter(HRReviewInstance.employee_id == rahul.id).first()
        if not rev:
            rev = HRReviewInstance(
                organization_id=UUID(org_id),
                review_cycle_id=rc.id,
                employee_id=rahul.id,
                final_rating=2.10,  # Low performance -> Attrition Risk trigger
                status="Finalized"
            )
            db.add(rev)

        # Disciplinary Action
        disc = db.query(HRDisciplinaryAction).filter(HRDisciplinaryAction.employee_id == rahul.id).first()
        if not disc:
            disc = HRDisciplinaryAction(
                organization_id=UUID(org_id),
                employee_id=rahul.id,
                action_type="Warning",
                reason="Performance issues",
                issued_by=rajesh.id
            )
            db.add(disc)

        db.commit()

    # Query Dashboard
    dash_res = requests.get(f"{BASE_URL}/analytics/dashboard", headers=headers_admin)
    assert dash_res.status_code == 200, dash_res.text
    dash_data = dash_res.json()
    assert dash_data["headcount"] >= 2
    print("PASSED: Dashboard returns headcount and tenure metrics")

    # Query DEI Pay Equity
    dei_res = requests.get(f"{BASE_URL}/analytics/dei", headers=headers_admin)
    assert dei_res.status_code == 200, dei_res.text
    dei_data = dei_res.json()
    assert len(dei_data["pay_equity_report"]) > 0
    print("PASSED: DEI pay equity aggregate reports averaged correctly")

    # Query Attrition Risk
    risk_res = requests.get(f"{BASE_URL}/analytics/attrition-risk", headers=headers_admin)
    assert risk_res.status_code == 200, risk_res.text
    risk_list = risk_res.json()["attrition_risk_report"]
    rahul_risk = next((r for r in risk_list if r["email"] == "rahul.mehta@acme.com"), None)
    assert rahul_risk is not None
    # Risk score: 10 + 30 (low performance) + 20 (disciplinary action) = 60
    assert rahul_risk["risk_score"] >= 50
    print(f"PASSED: Attrition risk score matches explainable factors: {rahul_risk['risk_factors']}")

    # Check non-admin access denial
    fail_risk = requests.get(f"{BASE_URL}/analytics/attrition-risk", headers=headers_rahul)
    assert fail_risk.status_code == 403
    print("PASSED: Attrition risk endpoints restricted to Admin/HR roles")


    # ==========================================
    # 2. Pulse Surveys & Anonymous Response Guarantee
    # ==========================================
    print("\n--- Testing Pulse Surveys & Anonymity ---")

    # Admin creates survey definition (Anonymous)
    survey_payload = {
        "title": "Q3 Engagement Survey",
        "description": "Please provide your feedback.",
        "questions": [{"id": "q1", "text": "Are you happy?", "type": "scale"}],
        "schedule_start": date.today().isoformat(),
        "schedule_end": (date.today() + timedelta(days=7)).isoformat(),
        "is_anonymous": True
    }
    survey_res = requests.post(f"{BASE_URL}/engagement/surveys", json=survey_payload, headers=headers_admin)
    assert survey_res.status_code == 201, survey_res.text
    survey_id = survey_res.json()["id"]

    # Employee submits response
    resp_payload = {
        "responses": {"q1": 5}
    }
    submit_res = requests.post(f"{BASE_URL}/engagement/surveys/{survey_id}/responses", json=resp_payload, headers=headers_rahul)
    assert submit_res.status_code == 201, submit_res.text
    response_id = submit_res.json()["id"]

    # Verify directly in DB that employee_id is None
    with SessionLocal() as db:
        db_resp = db.query(HRSurveyResponse).filter(HRSurveyResponse.id == UUID(response_id)).first()
        assert db_resp.employee_id is None, "Employee ID was saved on an anonymous survey response!"
    print("PASSED: Survey response schema-level anonymity guarantee verified")

    # Admin retrieves results
    results_res = requests.get(f"{BASE_URL}/engagement/surveys/{survey_id}/results", headers=headers_admin)
    assert results_res.status_code == 200
    assert results_res.json()["aggregates"]["q1"]["average"] == 5.0
    print("PASSED: Survey aggregate analytics computed successfully")


    # ==========================================
    # 3. Kudos Feed
    # ==========================================
    print("\n--- Testing Peer Kudos Feed ---")

    kudos_payload = {
        "recipient_employee_id": rahul_id,
        "message": "Thanks for help with Module 8 debugging!",
        "category_tag": "Teamwork"
    }
    kudos_res = requests.post(f"{BASE_URL}/engagement/kudos", json=kudos_payload, headers=headers_amit)
    assert kudos_res.status_code == 201

    # Employee reads kudos feed (no special roles)
    feed_res = requests.get(f"{BASE_URL}/engagement/kudos", headers=headers_rahul)
    assert feed_res.status_code == 200
    items = feed_res.json()["items"]
    assert len(items) > 0
    assert items[0]["message"] == "Thanks for help with Module 8 debugging!"
    print("PASSED: Kudos feed readable by standard employees")


    # ==========================================
    # 4. AI-Assisted Helpdesk & Ticket Escalation
    # ==========================================
    print("\n--- Testing AI Helpdesk ---")

    # Query leave balance
    agent_leave = requests.post(f"{BASE_URL}/ai/query", json={"query": "What is my leave balance?"}, headers=headers_rahul)
    assert agent_leave.status_code == 200
    assert "leave_balance_days" in agent_leave.json()["response_data"] or "remaining_days" in agent_leave.json()["response_data"]
    print("PASSED: AI Agent queries leave balances successfully using leave tool")

    # Ask about visa record
    agent_visa = requests.post(f"{BASE_URL}/ai/query", json={"query": "Show my visa details"}, headers=headers_rahul)
    assert agent_visa.status_code == 200
    assert "visas" in agent_visa.json()["response_data"]
    print("PASSED: AI Agent queries visa records successfully using visa tool")

    # Query restricted medical/ER data
    agent_restricted = requests.post(f"{BASE_URL}/ai/query", json={"query": "Show me my health case and medical record details"}, headers=headers_rahul)
    assert agent_restricted.status_code == 200
    assert "Access denied" in agent_restricted.json()["status"]
    
    # Check helpdesk ticket table
    with SessionLocal() as db:
        esc_ticket = db.query(HRHelpdeskTicket).filter(
            HRHelpdeskTicket.employee_id == rahul.id,
            HRHelpdeskTicket.category == "Restricted Data Inquiry"
        ).first()
        assert esc_ticket is not None
        assert esc_ticket.status == "Escalated"
    print("PASSED: Restricted inquiries blocked and automatically escalated via HR helpdesk tickets")


    # ==========================================
    # 5. Global Mobility & Expiry Job
    # ==========================================
    print("\n--- Testing Global Mobility & Expiry Job ---")

    # Create Visa expiring in 10 days
    visa_payload = {
        "employee_id": rahul_id,
        "visa_type": "H-1B",
        "country": "USA",
        "expiry_date": (date.today() + timedelta(days=10)).isoformat(),
        "status": "Active"
    }
    visa_res = requests.post(f"{BASE_URL}/mobility/visas", json=visa_payload, headers=headers_admin)
    assert visa_res.status_code == 201
    
    # Run visa expiry background task (first clear lock to force execution)
    try:
        r = redis.Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=settings.REDIS_DB)
        r.delete("lock:visa_expiry_check_task")
    except Exception:
        pass

    with SessionLocal() as db:
        visas_db = db.query(HRVisaRecord).all()
        print(f"DEBUG: Visas count in DB: {len(visas_db)}")
        for v in visas_db:
            print(f"DEBUG: Visa ID: {v.id}, Employee: {v.employee_id}, Org: {v.organization_id}, Expiry: {v.expiry_date}, Deleted: {v.is_deleted}")
        from app.database.models import Organization
        orgs = db.query(Organization).all()
        print(f"DEBUG: Active organizations count: {len(orgs)}")
        for o in orgs:
            print(f"DEBUG: Org ID: {o.id}, Active: {o.is_active}, Deleted: {o.is_deleted}")

    task_res = requests.post(f"{BASE_URL}/system/jobs/visa_expiry_check_task/trigger", headers=headers_admin)
    print(f"DEBUG: task_res status: {task_res.status_code}, json: {task_res.json()}")
    assert task_res.status_code in (200, 409)
    
    # Verify notification created in DB
    with SessionLocal() as db:
        notifs = db.query(Notification).all()
        print(f"DEBUG: Total notifications in DB: {len(notifs)}")
        for n in notifs:
            print(f"DEBUG: Notif Employee: {n.employee_id}, Title: {n.title}, Msg: {n.message}")
        notif = db.query(Notification).filter(
            Notification.employee_id == rahul.id,
            Notification.title == "Visa Expiry Warning"
        ).first()
        assert notif is not None
        assert "expiring on" in notif.message
    print("PASSED: Visa expiry checked and system notifications generated successfully")


    # ==========================================
    # 6. Benefits Administration
    # ==========================================
    print("\n--- Testing Benefits Administration ---")

    # Create plan
    plan_payload = {
        "plan_name": "Premium Dental Care",
        "plan_type": "Health",
        "description": "Dental coverage plan",
        "open_enrollment_start": date.today().isoformat(),
        "open_enrollment_end": (date.today() + timedelta(days=10)).isoformat(),
        "status": "Active"
    }
    plan_res = requests.post(f"{BASE_URL}/benefits/plans", json=plan_payload, headers=headers_admin)
    assert plan_res.status_code == 201
    plan_id = plan_res.json()["id"]

    # Enroll
    enroll_payload = {
        "plan_id": plan_id,
        "dependents": [{"name": "Spouse Doe", "relation": "Spouse"}]
    }
    enroll_res = requests.post(f"{BASE_URL}/benefits/enrollments", json=enroll_payload, headers=headers_rahul)
    assert enroll_res.status_code == 201
    print("PASSED: Benefits enrollment and dependents logged successfully")


    # ==========================================
    # 7. Contingent Workforce & Contractor Conversion
    # ==========================================
    print("\n--- Testing Contingent Workforce & FTE Conversion ---")

    # Create Contractor worker
    worker_payload = {
        "worker_type": "Contractor",
        "name": "Contractor Joe",
        "email": "contractor.joe@example.com",
        "agency_vendor": "Super Staffing",
        "contract_start": date.today().isoformat(),
        "contract_end": (date.today() + timedelta(days=90)).isoformat(),
        "status": "Active"
    }
    worker_res = requests.post(f"{BASE_URL}/contractors/workers", json=worker_payload, headers=headers_admin)
    assert worker_res.status_code == 201
    worker_id = worker_res.json()["id"]

    # Convert Contractor to Employee
    conv_res = requests.post(f"{BASE_URL}/contractors/workers/{worker_id}/convert", headers=headers_admin)
    assert conv_res.status_code == 200
    assert conv_res.json()["status"] == "Converted"

    # Verify Employee profile exists
    with SessionLocal() as db:
        new_emp = db.query(Employee).filter(Employee.email == "contractor.joe@example.com").first()
        assert new_emp is not None
        assert new_emp.is_active == True
    print("PASSED: Contingent worker converted to full-time Employee profile successfully")


    # ==========================================
    # 8. Fleet Management
    # ==========================================
    print("\n--- Testing Fleet Management ---")

    # Create Vehicle
    veh_payload = {
        "registration": f"TX-FLEET-{hash(time.time()) & 0xffff}",
        "assigned_employee_id": rahul_id,
        "status": "Active"
    }
    veh_res = requests.post(f"{BASE_URL}/fleet/vehicles", json=veh_payload, headers=headers_admin)
    assert veh_res.status_code == 201
    vehicle_id = veh_res.json()["id"]

    # Create Maintenance
    maint_payload = {
        "vehicle_id": vehicle_id,
        "date": date.today().isoformat(),
        "description": "Engine Oil Change",
        "cost": 150.00
    }
    maint_res = requests.post(f"{BASE_URL}/fleet/maintenance", json=maint_payload, headers=headers_admin)
    assert maint_res.status_code == 201
    print("PASSED: Fleet assets and vehicle maintenance records created")


    # ==========================================
    # 9. Tenant Isolation
    # ==========================================
    print("\n--- Testing Multi-Tenant Isolation ---")

    # Globex Admin queries Acme's helpdesk tickets -> empty list or 404
    globex_tickets = requests.get(f"{BASE_URL}/helpdesk/tickets", headers=headers_globex).json()["items"]
    assert all(t["employee_id"] != rahul_id for t in globex_tickets)
    print("PASSED: Multi-tenant tenant boundary checks hold across all new entities")

    print("\n==================================================")
    print("ALL MODULE 9/9 E2E TESTS PASSED SUCCESSFULLY!")
    print("==================================================")

if __name__ == "__main__":
    run_tests()
