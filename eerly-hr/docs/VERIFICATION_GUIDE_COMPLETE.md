# Eerly HR — Complete Verification Guide
### Works in both FastAPI Swagger UI and the HTML Console

---

## PART 0 — Start the API Server

```bash
docker compose up -d
```

- Swagger UI: http://127.0.0.1:8060/docs
- HTML Console: Open desktop/eerly_hr.html in Chrome/Edge

---

## PART 1 — All Login Credentials (Password for everyone: password123)

### Org A — Acme Corp (India / INR payroll)
| Name | Email | Role |
|---|---|---|
| Rajesh Kumar | rajesh.kumar@acme.com | Administrator |
| Priya Sharma | priya.sharma@acme.com | Manager + Recruiter |
| Rahul Mehta | rahul.mehta@acme.com | Employee |
| Sneha Reddy | sneha.reddy@acme.com | Employee + H&S Officer + Ethics |
| Amit Patel | amit.patel@acme.com | Employee |
| Vikram Singh | vikram.singh@acme.com | Employee |

### Org B — Globex Corp (USA / USD payroll)
| Name | Email | Role |
|---|---|---|
| Sanjay Patel | sanjay.patel@globex.com | Administrator |
| Deepa Nair | deepa.nair@globex.com | Manager + Recruiter |
| Rohan Das | rohan.das@globex.com | Employee |
| Nisha Iyer | nisha.iyer@globex.com | Employee |
| Arjun Rao | arjun.rao@globex.com | Employee |

---

## PART 2 — How to Log In

### Swagger UI (http://127.0.0.1:8060/docs)
1. Click the green Authorize button (top-right).
2. Under OAuth2PasswordBearer, enter:
   - username: rajesh.kumar@acme.com
   - password: password123
3. Click Authorize, then Close.
4. All requests now carry Authorization: Bearer <token> automatically.

To switch user: Authorize > Logout > enter new credentials.

### HTML Console (desktop/eerly_hr.html)
1. Open the file in Chrome/Edge.
2. Click a Quick Select button in the sidebar:
   - Admin (Acme): rajesh.kumar@acme.com / password123
   - Ethics/H&S Officer: sneha.reddy@acme.com / password123
   - Employee (Acme): rahul.mehta@acme.com / password123
   - Admin (Globex): sanjay.patel@globex.com / password123
3. Click Log in.

For isolation testing: open an Incognito window, load the same HTML file, log in as a different org's user.

---

## PART 3 — Core HR Tests

### 3.1 Who Am I?
Swagger: Auth & Identity Management > GET /api/v1/auth/me > Try it out > Execute
HTML Console: Raw request tab > Method: GET > Path: /auth/me > Send request
Expected: your profile with email, organization_id, roles

### 3.2 List Employees
Swagger: Employee Management > GET /api/v1/employees > Execute
HTML Console: Employees tab > List / fetch employees > List all (my org)
Expected (Acme Admin): 6 employees — Rajesh, Priya, Rahul, Sneha, Amit, Vikram

### 3.3 Create Employee
Swagger: POST /api/v1/employees > body:
{
  "email": "arun.v@acme.com",
  "password_hash": "test_hash_only",
  "first_name": "Arun",
  "last_name": "Venkatesh"
}
HTML Console: Employees tab > Create employee card > fill fields > Create
Expected: 201 Created with new id — copy it for use below

### 3.4 Create Department
Swagger: POST /api/v1/departments > body: {"name": "Product Management"}
HTML Console: Departments tab > Create department > name: Product Management > Create
Expected: 201 Created

### 3.5 Request Leave (login as Rahul or any employee)
Swagger: Leave Management > POST /api/v1/leaves > body:
{
  "employee_id": "PASTE_RAHUL_ID_HERE",
  "leave_type": "Sick",
  "start_date": "2026-09-01",
  "end_date": "2026-09-03"
}
Find Rahul ID: GET /api/v1/employees > look for rahul.mehta@acme.com > copy id
HTML Console: Leaves tab > Create leave request > fill fields > Submit Request
Expected: 201 Created, "status": "Pending" — copy the leave id

### 3.6 Approve Leave (login as Priya or Rajesh)
Swagger: POST /api/v1/leaves/{leave_id}/approve > paste leave id > Execute
HTML Console: Leaves tab > Approve leave request > paste ID > Approve
Expected: 200 OK, "status": "Approved"

---

## PART 4 — Payroll Tests (Must be logged in as Rajesh — Admin)

### Pre-seeded Salary Structures (Acme)
| Employee | Basic | HRA | Allowances |
|---|---|---|---|
| Rajesh Kumar | 80000 INR | 40000 | 30000 |
| Priya Sharma | 60000 INR | 30000 | 20000 |
| Rahul Mehta | 35000 INR | 17500 | 12500 |
| Vikram Singh | 10000 INR | 5000 | 3000 |

### 4.1 View Salary Structure
Swagger: Payroll Management > GET /api/v1/payroll/salary-structures/{employee_id} > paste ID > Execute
RBAC test: Login as Rahul, fetch Rajesh's structure. Expected: 403 Forbidden

### 4.2 Run Payroll
Swagger: POST /api/v1/payroll/runs > body:
{
  "pay_period": "2026-07",
  "run_type": "Regular",
  "reprocess": false
}
HTML Console: Payroll Runs & Slabs tab > period: 2026-07 > Start Payroll Run
Expected: 201 Created with payslips (PF=12% of basic, ESI=0.75% if gross<=21000, TDS applied)

Idempotency check:
- Run same request again with "reprocess": false -> Expected: 409 Conflict
- Run with "reprocess": true -> Expected: 201 Created (old run soft-deleted)

### 4.3 View Payslips
Swagger: GET /api/v1/payroll/payslips > Execute
Expected: list of payslips from the run above

---

## PART 5 — Recruiting & ATS (Login as Priya or Rajesh)

### 5.1 Create Job Requisition
Swagger: Recruiting & Pipeline > POST /api/v1/recruiting/requisitions > body:
{
  "title": "Senior Python Developer",
  "target_headcount": 2,
  "justification": "Q4 product expansion"
}
Expected: 201 Created, "status": "Pending" — copy requisition id

### 5.2 Create Candidate
Swagger: POST /api/v1/recruiting/candidates > body:
{
  "first_name": "Dev",
  "last_name": "Applicant",
  "email": "dev.applicant@test.com",
  "phone": "+919876543210",
  "source": "LinkedIn"
}
Expected: 201 Created — copy candidate id

### 5.3 Create Pipeline Stage
Swagger: POST /api/v1/recruiting/pipeline-stages > body:
{
  "stage_name": "Technical Interview",
  "sequence": 2
}
Expected: 201 Created — copy stage id

### 5.4 Move Candidate to Stage
Swagger: POST /api/v1/recruiting/candidates/{candidate_id}/move > body:
{
  "target_stage_id": "PASTE_STAGE_ID_HERE"
}
Expected: 200 OK

---

## PART 6 — Onboarding & Offboarding (Login as Priya or Rajesh)

### 6.1 Create Onboarding Template
Swagger: Onboarding & Offboarding > POST /api/v1/onboarding/templates > body:
{
  "template_name": "India Standard Onboarding",
  "description": "Standard checklist for Indian hires",
  "tasks": [
    {"task_name": "Submit PAN Card scan", "sequence": 1, "days_from_start": -5},
    {"task_name": "Complete BGV declaration", "sequence": 2, "days_from_start": -2},
    {"task_name": "IT equipment handover", "sequence": 3, "days_from_start": 0}
  ]
}
Expected: 201 Created — copy template id

### 6.2 Start Onboarding Instance
Swagger: POST /api/v1/onboarding/instances > body:
{
  "template_id": "PASTE_TEMPLATE_ID_HERE",
  "employee_id": "PASTE_EMPLOYEE_ID_HERE",
  "start_date": "2026-09-01"
}
Expected: 201 Created with generated task list

---

## PART 7 — Performance & PIP

Pre-seeded: Rahul Mehta has an active PIP and goal in "H1 2026 Review Cycle"

### 7.1 List Review Cycles
Swagger: Performance & Goals Management > GET /api/v1/performance/cycles > Execute
Expected: "H1 2026 Review Cycle" is visible

### 7.2 Create New Review Cycle
Swagger: POST /api/v1/performance/cycles > body:
{
  "name": "Q3 2026 Review",
  "period_start": "2026-07-01",
  "period_end": "2026-09-30",
  "status": "Planning"
}
Expected: 201 Created — copy cycle id

### 7.3 Create a Goal
Swagger: POST /api/v1/performance/goals > body:
{
  "employee_id": "PASTE_EMPLOYEE_ID_HERE",
  "review_cycle_id": "PASTE_CYCLE_ID_HERE",
  "description": "Improve code review turnaround",
  "target_metric": "Review 100% of PRs within 24 hours",
  "weight": "30.00",
  "status": "Active"
}
Expected: 201 Created

### 7.4 Issue a PIP (Login as Priya or Rajesh)
Swagger: POST /api/v1/performance/pips > body:
{
  "employee_id": "PASTE_AMIT_OR_VIKRAM_ID_HERE",
  "reason": "Missed Q2 sales targets by 40%.",
  "goals_to_address": "Hit 90% of monthly target for 3 consecutive months.",
  "start_date": "2026-08-01",
  "target_end_date": "2026-10-31",
  "check_in_frequency": "Weekly"
}
Expected: 201 Created, "status": "Active"

### 7.5 View Pre-seeded PIP for Rahul
Swagger: GET /api/v1/performance/pips > Execute
Expected: Rahul's PIP "Performance below expectations in H1"

---

## PART 8 — Health & Safety (Login as Sneha Reddy — H&S Officer)

### 8.1 Report Incident
Swagger: Health & Safety Management > POST /api/v1/health-safety/incidents > body:
{
  "incident_date": "2026-07-21",
  "incident_type": "Ergonomic strain",
  "severity": "Low",
  "description": "Wrist strain from poor desk height.",
  "reported_by_employee_id": "PASTE_ANY_EMPLOYEE_ID_HERE"
}
Expected: 201 Created — copy incident id

### 8.2 Security Masking Test
Login as Priya Sharma (Manager, not H&S):
- GET /api/v1/health-safety/incidents/{incident_id}
- Expected: sensitive fields show [MASKED]

Login as Sneha Reddy (H&S Officer):
- Same GET
- Expected: full unmasked details

---

## PART 9 — Employee Relations & Grievances

### 9.1 File Anonymous Grievance (any employee)
Swagger: Employee Relations > POST /api/v1/employee-relations/grievances > body:
{
  "anonymity_requested": true,
  "category": "Policy Violation",
  "description": "Manager requiring work on national holidays without compensatory off."
}
Expected: 201 Created
DB check: filed_by column must be NULL for this record

### 9.2 View All Grievances (Ethics Officer Only)
Login as Sneha: GET /api/v1/employee-relations/grievances -> all visible
Login as Rahul: same GET -> Expected: 403 Forbidden

---

## PART 10 — Leave of Absence (LOA)

Pre-seeded: Rahul has "Extended Medical" LOA 2026-07-01 to 2026-08-31

### 10.1 View Pre-seeded LOA
Swagger: Leave of Absence > GET /api/v1/loa/cases > Execute
Expected: Rahul's case, "status": "Active"

### 10.2 Create New LOA Case (Admin/Manager)
Swagger: POST /api/v1/loa/cases > body:
{
  "employee_id": "PASTE_SNEHA_ID_HERE",
  "loa_type": "FMLA Medical Leave",
  "start_date": "2026-09-01",
  "expected_end_date": "2026-11-30",
  "status": "Pending",
  "job_protection_status": "Protected"
}
Expected: 201 Created — copy case id

### 10.3 Add Extension Request
Swagger: POST /api/v1/loa/cases/{case_id}/extensions > body:
{
  "requested_new_end_date": "2026-12-31",
  "reason": "Doctor recommended 4 additional weeks of rest."
}
Expected: 201 Created, "approved": false

---

## PART 11 — Travel & Expenses (Login as Rahul to submit, Priya to approve)

### 11.1 Submit Travel Request
Swagger: Travel Management > POST /api/v1/travel/requests > body:
{
  "purpose": "Client QBR in Bangalore",
  "destination": "Bangalore, India",
  "destination_tier": "Domestic",
  "start_date": "2026-09-10",
  "end_date": "2026-09-12",
  "estimated_cost": "15000.00"
}
Expected: 201 Created, "status": "Pending" — copy travel request id

### 11.2 Submit Expense Claim
Swagger: Expense Management > POST /api/v1/expenses/claims > body:
{
  "travel_request_id": "PASTE_TRAVEL_REQUEST_ID_HERE",
  "currency": "INR",
  "line_items": [
    {
      "category": "Lodging",
      "amount": "4500.00",
      "currency": "INR",
      "expense_date": "2026-09-10",
      "receipt_url": "https://receipts.example.com/lodge.pdf"
    },
    {
      "category": "Meals",
      "amount": "800.00",
      "currency": "INR",
      "expense_date": "2026-09-11",
      "receipt_url": "https://receipts.example.com/meal.pdf"
    }
  ]
}
Expected: 201 Created

---

## PART 12 — Document Vault (Login as Rajesh — Admin)

### 12.1 Create Document Type
Swagger: Document Management > POST /api/v1/documents/types > body:
{
  "name": "Medical Certificate",
  "description": "LOA or health-related documents",
  "retention_period_days": 730,
  "confidentiality_tier": "Highly-Confidential"
}
Expected: 201 Created — copy type id

### 12.2 Upload Document Record
Swagger: POST /api/v1/documents > body:
{
  "name": "Rahul_Medical_Cert.pdf",
  "document_type_id": "PASTE_DOC_TYPE_ID_HERE",
  "employee_id": "PASTE_RAHUL_ID_HERE",
  "confidentiality_tier": "Highly-Confidential",
  "storage_key": "s3://eerly-hr-docs/medical/rahul_cert.pdf",
  "storage_backend": "S3",
  "file_metadata": {"file_size": 102400, "mime_type": "application/pdf"},
  "expiry_date": "2027-07-21"
}
HTML Console: Vault & Upload tab > fill fields > Upload Document
Expected: 201 Created

---

## PART 13 — TENANT ISOLATION TEST (Most Important Security Check)

Setup:
- Window 1 (Normal): login as rajesh.kumar@acme.com
- Window 2 (Incognito): login as sanjay.patel@globex.com

Test 1: Employee List
In Window 2: GET /api/v1/employees
Expected: ONLY Globex employees. Acme employees must NOT appear.

Test 2: Cross-Tenant Fetch Blocked
In Window 1: GET /api/v1/employees -> copy Rajesh Kumar's id
In Window 2:
  Swagger: GET /api/v1/employees/{employee_id} -> paste Rajesh's id
  HTML Console: Raw request > GET > /employees/RAJESH_UUID
Expected: 404 Not Found (Globex cannot access Acme records)

Test 3: Leave Isolation
In Window 2: GET /api/v1/leaves
Expected: Only Globex leaves. Zero Acme records.

Test 4: Payroll Isolation
In Window 2: GET /api/v1/payroll/payslips
Expected: Only Globex payslips. Zero Acme records.

---

## PART 14 — RBAC Permission Tests

Test: Employee Cannot Create Another Employee
Login as Rahul Mehta
POST /api/v1/employees with {"email":"x@acme.com","password_hash":"x","first_name":"X","last_name":"X"}
Expected: 403 Forbidden

Test: Employee Cannot Create Department
POST /api/v1/departments with {"name": "My Dept"}
Expected: 403 Forbidden

Test: Employee Can Only See Own Salary
As Rahul: GET /api/v1/payroll/salary-structures/{rajesh_id} -> 403 Forbidden
As Rahul: GET /api/v1/payroll/salary-structures/{rahul_id} -> 200 OK (35000 INR basic)

Test: H&S Masking for Non-Officers
As Amit Patel: GET /api/v1/health-safety/incidents/{id}
Expected: 200 OK but sensitive fields show [MASKED]

---

## PART 15 — System & Background Jobs

Health Check (no auth needed):
Swagger: GET /api/v1/health -> Execute
HTML Console: Click Check health button
Expected: {"status": "ok", "database": "connected"}

Trigger Jobs (Admin only):
Swagger: System > POST /api/v1/system/jobs/leave_reminders/trigger -> Execute
Expected: 200 OK {"status": "triggered"}

---

## QUICK REFERENCE TABLE

| Test | Login | Endpoint | Expected |
|---|---|---|---|
| List own employees | Any | GET /employees | Only own org |
| Cross-tenant block | Globex Admin | GET /employees/{acme_id} | 404 |
| Create employee | Admin | POST /employees | 201 |
| Employee blocked from create | Employee | POST /employees | 403 |
| Own salary | Employee | GET /payroll/salary-structures/{own_id} | 200 |
| Other salary blocked | Employee | GET /payroll/salary-structures/{other_id} | 403 |
| Payroll run | Admin | POST /payroll/runs | 201 with payslips |
| Payroll duplicate | Admin | POST /payroll/runs (no reprocess) | 409 Conflict |
| Anonymous grievance | Any employee | POST /employee-relations/grievances | filed_by=NULL |
| H&S masking | Manager only | GET /health-safety/incidents/{id} | [MASKED] fields |
| Leave request | Any employee | POST /leaves | 201, status=Pending |
| Leave approval | Manager/Admin | POST /leaves/{id}/approve | status=Approved |
| PIP creation | Manager/Admin | POST /performance/pips | 201, status=Active |
| LOA case | Admin/Manager | POST /loa/cases | 201 |
| Payroll isolation | Globex Admin | GET /payroll/payslips | Only Globex payslips |
