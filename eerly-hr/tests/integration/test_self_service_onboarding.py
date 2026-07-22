import pytest
from fastapi.testclient import TestClient
from app.api.main import app

client = TestClient(app)

def test_self_service_onboarding_end_to_end(db_transaction):
    """End-to-end test of self-service organization registration, initial admin setup,
    subsequent employee provisioning, core module usage, and strict multi-tenant isolation.
    """

    # 1. Register new Organization 'Org C' with a brand-new Admin user
    reg_payload = {
        "organization_name": "Org C",
        "subscription_plan": "Enterprise",
        "admin_email": "admin@orgc.com",
        "admin_password": "OrgCAdminPassword123!",
        "admin_first_name": "OrgC",
        "admin_last_name": "Admin"
    }
    reg_resp = client.post("/api/v1/auth/register-organization", json=reg_payload)
    assert reg_resp.status_code == 201, f"Registration failed: {reg_resp.text}"
    reg_data = reg_resp.json()
    
    assert "access_token" in reg_data
    assert reg_data["organization_name"] == "Org C"
    org_c_id = reg_data["organization_id"]
    admin_c_id = reg_data["admin_employee_id"]
    admin_token = reg_data["access_token"]
    
    headers_admin = {"Authorization": f"Bearer {admin_token}"}

    # 2. Verify Login works for the self-registered Admin
    login_resp = client.post("/api/v1/auth/login", data={
        "username": "admin@orgc.com",
        "password": "OrgCAdminPassword123!"
    })
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    assert "access_token" in login_resp.json()

    # 3. As Org C Admin, create a new employee 'staff@orgc.com' in Org C
    emp_payload = {
        "email": "staff@orgc.com",
        "first_name": "Staff",
        "last_name": "User"
    }
    create_emp_resp = client.post("/api/v1/employees", json=emp_payload, headers=headers_admin)
    assert create_emp_resp.status_code == 201, f"Create employee failed: {create_emp_resp.text}"
    staff_c = create_emp_resp.json()
    assert staff_c["email"] == "staff@orgc.com"
    assert staff_c["organization_id"] == org_c_id

    # 4. As Org C Admin, create a department and a leave request for staff@orgc.com
    dept_resp = client.post("/api/v1/departments", json={"name": "Engineering Org C"}, headers=headers_admin)
    assert dept_resp.status_code == 201, f"Create department failed: {dept_resp.text}"
    dept_c = dept_resp.json()
    assert dept_c["name"] == "Engineering Org C"
    assert dept_c["organization_id"] == org_c_id

    leave_payload = {
        "employee_id": staff_c["id"],
        "leave_type": "Casual",
        "start_date": "2026-08-01",
        "end_date": "2026-08-03"
    }
    leave_resp = client.post("/api/v1/leaves", json=leave_payload, headers=headers_admin)
    assert leave_resp.status_code == 201, f"Create leave failed: {leave_resp.text}"
    leave_c = leave_resp.json()
    assert leave_c["employee_id"] == staff_c["id"]
    assert leave_c["organization_id"] == org_c_id

    # 5. Verify Cross-Tenant Isolation: Org C Admin cannot see Acme Corp or Globex Corp data
    dept_list_resp = client.get("/api/v1/departments", headers=headers_admin)
    assert dept_list_resp.status_code == 200
    depts = dept_list_resp.json()["items"] if "items" in dept_list_resp.json() else dept_list_resp.json()
    dept_names = [d["name"] for d in depts]
    
    assert "Engineering Org C" in dept_names
    assert "Engineering" not in dept_names  # Acme Corp's department
    assert "Sales" not in dept_names        # Acme Corp's department

    emp_list_resp = client.get("/api/v1/employees", headers=headers_admin)
    assert emp_list_resp.status_code == 200
    emps = emp_list_resp.json()["items"] if "items" in emp_list_resp.json() else emp_list_resp.json()
    emp_emails = [e["email"] for e in emps]
    
    assert "admin@orgc.com" in emp_emails
    assert "staff@orgc.com" in emp_emails
    assert "rajesh.kumar@acme.com" not in emp_emails  # Acme Corp employee
    assert "sanjay.patel@globex.com" not in emp_emails # Globex Corp employee
