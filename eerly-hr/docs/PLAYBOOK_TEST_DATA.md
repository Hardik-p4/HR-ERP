# Eerly HR — Combined Test Data Playbook

This playbook provides copy-pasteable REST API commands, concrete JSON payloads, and verification steps for all the new enterprise modules in the Eerly HR standalone ERP.

For all API testing, you can copy these payloads directly into the **Raw request** tab of the local console at [eerly_hr.html](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/desktop/eerly_hr.html), or use `curl` from your terminal.

---

## 1. Document Management
Verify document uploads, version history, and document type categorization.
*   **Source File**: [documents.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/documents.py)

### Step 1: Create a Document Type (Admins Only)
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/documents/types`
*   **JSON Payload**:
    ```json
    {
      "name": "Medical Certificate",
      "description": "Statutory health check or LOA verification",
      "retention_period_days": 365,
      "confidentiality_tier": "Highly-Confidential"
    }
    ```
*   **Expected Response**: `201 Created` with a new `id` (e.g. `doc_type_id`).

### Step 2: Upload/Create a Document
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/documents`
*   **JSON Payload** (Replace `<DOC_TYPE_UUID>` and `<EMPLOYEE_UUID>`):
    ```json
    {
      "name": "Health Clearance.pdf",
      "document_type_id": "<DOC_TYPE_UUID>",
      "employee_id": "<EMPLOYEE_UUID>",
      "confidentiality_tier": "Highly-Confidential",
      "storage_key": "s3://eerly-hr-docs/medical/clearance.pdf",
      "storage_backend": "S3",
      "file_metadata": {
        "file_size": 204857,
        "mime_type": "application/pdf"
      },
      "expiry_date": "2027-12-31"
    }
    ```
*   **Expected Response**: `201 Created` with a new `id` (e.g. `document_id`).

### Step 3: Fetch Document with Audit Trail
*   **HTTP Method**: `GET`
*   **Path**: `/api/v1/documents/<DOCUMENT_UUID>`
*   **Expected Response**: `200 OK` showing file detail.
*   **DB Verification**: Check the audit log table `hr_document_access_logs` to ensure a `view` action was logged for this document ID.

---

## 2. Travel & Expense Management
Verify per-diem logic, corporate card matching, policy flag triggers, and multi-tier approval.
*   **Source Files**: [travel.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/travel.py) | [expenses.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/expenses.py)

### Step 1: Submit Travel Request
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/travel/requests`
*   **JSON Payload** (Replace `<EMPLOYEE_UUID>`):
    ```json
    {
      "employee_id": "<EMPLOYEE_UUID>",
      "purpose": "Client QBR in Bangalore",
      "destination": "Bangalore, India",
      "destination_tier": "Domestic",
      "start_date": "2026-08-01",
      "end_date": "2026-08-05",
      "estimated_cost": "500.00"
    }
    ```
*   **Expected Response**: `201 Created` with `status: Pending`.

### Step 2: Submit Expense Claim with Line Items
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/expenses/claims`
*   **JSON Payload** (Replace `<EMPLOYEE_UUID>` and `<TRAVEL_REQUEST_UUID>`):
    ```json
    {
      "employee_id": "<EMPLOYEE_UUID>",
      "travel_request_id": "<TRAVEL_REQUEST_UUID>",
      "currency": "INR",
      "line_items": [
        {
          "category": "Lodging",
          "amount": "8000.00",
          "currency": "INR",
          "expense_date": "2026-08-02",
          "receipt_url": "s3://receipts/lodge.png"
        },
        {
          "category": "Meals",
          "amount": "12000.00",
          "currency": "INR",
          "expense_date": "2026-08-03",
          "receipt_url": "s3://receipts/meals.png"
        }
      ]
    }
    ```
*   **Expected Response**: `201 Created`. If the meal cost exceeds the per-diem rate, verify if a policy violation warning or audit warning is raised.

---

## 3. Payroll Engine
Verify basic salary adjustments, progressive tax slab calculations, and reprocess idempotency.
*   **Source File**: [payroll.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/payroll.py)

### Step 1: Create a Tax Slab (Admins Only)
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/payroll/tax-slabs`
*   **JSON Payload**:
    ```json
    {
      "country_code": "IN",
      "income_from": "900000.00",
      "income_to": "1200000.00",
      "rate": "0.15",
      "effective_from": "2026-04-01"
    }
    ```
*   **Expected Response**: `201 Created`.

### Step 2: Propose a Compensation Revision
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/payroll/compensation-revisions`
*   **JSON Payload** (Replace `<EMPLOYEE_UUID>`):
    ```json
    {
      "employee_id": "<EMPLOYEE_UUID>",
      "revision_reason": "Annual Promotion",
      "effective_date": "2026-09-01",
      "proposed_basic": "120000.00",
      "proposed_hra": "60000.00",
      "proposed_allowances": "40000.00",
      "proposed_bonus": "15000.00",
      "currency": "INR"
    }
    ```
*   **Expected Response**: `201 Created` with a revision `id` and status `Pending`.

### Step 3: Run Payroll for a Period
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/payroll/runs`
*   **JSON Payload**:
    ```json
    {
      "pay_period": "2026-07",
      "run_type": "Regular",
      "reprocess": false
    }
    ```
*   **Expected Response**: `201 Created` containing the run ID and processed payslips.
*   **Idempotency Check**: Run the exact request again with `"reprocess": false`. It should fail with `409 Conflict`. Change `"reprocess": true` to run it successfully.

---

## 4. Recruiting & Applicant Tracking (ATS)
Verify ATS workflow: Candidate -> Stage Moves -> Interview Scorecard -> Conversion to Employee.
*   **Source File**: [recruiting.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/recruiting.py)

### Step 1: Create a Job Requisition
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/recruiting/requisitions`
*   **JSON Payload** (Replace `<JOB_GRADE_UUID>` and `<JOB_FAMILY_UUID>`):
    ```json
    {
      "title": "Lead Python Developer",
      "department_id": null,
      "job_grade_id": "<JOB_GRADE_UUID>",
      "job_family_id": "<JOB_FAMILY_UUID>",
      "target_headcount": 1,
      "justification": "Expanding engineering team for new client integrations."
    }
    ```
*   **Expected Response**: `201 Created` with status `Pending`.

### Step 2: Create a Candidate Profile
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/recruiting/candidates`
*   **JSON Payload** (Replace `<REQUISITION_UUID>`):
    ```json
    {
      "first_name": "Dev",
      "last_name": "Applicant",
      "email": "dev.applicant@gmail.com",
      "phone": "+919876543210",
      "job_requisition_id": "<REQUISITION_UUID>",
      "source": "Referral"
    }
    ```
*   **Expected Response**: `201 Created` with Candidate `id`.

### Step 3: Move Candidate to Interview Stage
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/recruiting/candidates/<CANDIDATE_UUID>/move`
*   **JSON Payload** (Use the UUID of your `Interview` stage):
    ```json
    {
      "target_stage_id": "<INTERVIEW_STAGE_UUID>"
    }
    ```
*   **Expected Response**: `200 OK`.

### Step 4: Schedule an Interview & Submit Scorecard
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/recruiting/interviews`
*   **JSON Payload** (Replace `<CANDIDATE_UUID>` and `<INTERVIEWER_UUID>`):
    ```json
    {
      "candidate_id": "<CANDIDATE_UUID>",
      "interview_type": "Technical Round",
      "scheduled_at": "2026-08-10T14:30:00Z",
      "interviewer_id": "<INTERVIEWER_UUID>"
    }
    ```
*   **Expected Response**: `201 Created` with Interview `id`. Next, submit a scorecard:
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/recruiting/interviews/<INTERVIEW_UUID>/scorecard`
*   **JSON Payload**:
    ```json
    {
      "overall_recommendation": "Strong Hire",
      "feedback_notes": "Excellent system design and Python syntax knowledge.",
      "ratings": {
        "coding": 5,
        "design": 4,
        "communication": 4
      }
    }
    ```

### Step 5: Extend Offer & Convert to Employee
Create an offer, transition it to `Accepted`, and convert the candidate.
*   **Convert Endpoint**: `POST` `/api/v1/recruiting/candidates/<CANDIDATE_UUID>/convert`
*   **JSON Payload**: `{}` (Empty JSON)
*   **Expected Response**: `200 OK` returning the new Employee record.

---

## 5. Onboarding & Offboarding
Verify templates and workflow instances.
*   **Source Files**: [onboarding.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/onboarding.py) | [offboarding.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/offboarding.py)

### Step 1: Create an Onboarding Template
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/onboarding/templates`
*   **JSON Payload**:
    ```json
    {
      "template_name": "Standard India Onboarding",
      "description": "Required steps for Mumbai/Bangalore hires",
      "tasks": [
        {"task_name": "Submit PAN/PAN card scan", "sequence": 1, "days_from_start": -5},
        {"task_name": "Complete BGV disclosure", "sequence": 2, "days_from_start": -2},
        {"task_name": "Laptop Setup & Provisioning", "sequence": 3, "days_from_start": 0}
      ]
    }
    ```
*   **Expected Response**: `201 Created`.

### Step 2: Trigger Onboarding Instance
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/onboarding/instances`
*   **JSON Payload** (Replace `<TEMPLATE_UUID>` and `<EMPLOYEE_UUID>`):
    ```json
    {
      "template_id": "<TEMPLATE_UUID>",
      "employee_id": "<EMPLOYEE_UUID>",
      "start_date": "2026-08-01"
    }
    ```
*   **Expected Response**: `201 Created` containing a generated task list.

---

## 6. Performance & Goals (PIP)
Verify goal setting, review cycles, and Performance Improvement Plans (PIP).
*   **Source File**: [performance.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/performance.py)

### Step 1: Create a Performance Review Cycle
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/performance/review-cycles`
*   **JSON Payload**:
    ```json
    {
      "name": "Q3 2026 Evaluation Cycle",
      "period_start": "2026-07-01",
      "period_end": "2026-09-30",
      "status": "Planning"
    }
    ```
*   **Expected Response**: `201 Created`.

### Step 2: Issue a PIP (Performance Improvement Plan)
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/performance/pips`
*   **JSON Payload** (Replace `<EMPLOYEE_UUID>`):
    ```json
    {
      "employee_id": "<EMPLOYEE_UUID>",
      "reason": "Repeated failure to meet sprint deliverables.",
      "goals_to_address": "Must achieve 90% completion on committed issues for 3 sprints.",
      "start_date": "2026-07-20",
      "target_end_date": "2026-09-20",
      "check_in_frequency": "Weekly"
    }
    ```
*   **Expected Response**: `201 Created` with status `Active`.

---

## 7. Health & Safety Case Management
Verify reporting and RLS details masking.
*   **Source File**: [health_safety.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/health_safety.py)

### Step 1: Log a Safety Incident
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/health-safety/incidents`
*   **JSON Payload** (Replace `<EMPLOYEE_UUID>`):
    ```json
    {
      "incident_date": "2026-07-20",
      "incident_type": "Ergonomic strain / repetitive stress",
      "severity": "Low",
      "description": "Repetitive strain in wrist due to desk height setup.",
      "reported_by_employee_id": "<EMPLOYEE_UUID>"
    }
    ```
*   **Expected Response**: `201 Created`.

### Step 2: Verify Manager Security Masking
*   Log in as a standard **Manager** who is not a designated Health & Safety officer.
*   **HTTP Method**: `GET`
*   **Path**: `/api/v1/health-safety/incidents/<INCIDENT_UUID>`
*   **Expected Response**: Detail returns, but medical/incident sensitive fields will show `[MASKED]`.

---

## 8. Employee Relations & Compliance
Verify Grievances, ER Cases, and compliance completion logs.
*   **Source File**: [employee_relations.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/employee_relations.py)

### Step 1: File an Anonymous Grievance
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/employee-relations/grievances`
*   **JSON Payload**:
    ```json
    {
      "anonymity_requested": true,
      "category": "Policy Violation",
      "description": "Manager is requiring team to work on national holidays without compensatory off."
    }
    ```
*   **Expected Response**: `201 Created`.
*   **Anonymity Verification**: Check the database row `SELECT filed_by FROM hr_grievances;`. The `filed_by` column must be `NULL` to guarantee anonymity.

---

## 9. Leave of Absence (LOA)
Verify Leave of Absence requests and extensions.
*   **Source File**: [loa.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/loa.py)

### Step 1: Create an LOA Case
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/loa/cases`
*   **JSON Payload** (Replace `<EMPLOYEE_UUID>`):
    ```json
    {
      "employee_id": "<EMPLOYEE_UUID>",
      "loa_type": "FMLA Medical Leave",
      "start_date": "2026-08-01",
      "expected_end_date": "2026-10-31",
      "status": "Pending",
      "job_protection_status": "Protected"
    }
    ```
*   **Expected Response**: `201 Created` with Case `id`.

---

## 10. Admin Configuration
Verify Custom Fields and Approval Chain Definition.
*   **Source File**: [admin_config.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/admin_config.py)

### Step 1: Create Custom Field Definition
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/admin-config/custom-fields`
*   **JSON Payload**:
    ```json
    {
      "entity_type": "Employee",
      "field_name": "T-Shirt Size",
      "field_type": "dropdown",
      "required": false,
      "dropdown_options": {
        "options": ["S", "M", "L", "XL"]
      }
    }
    ```
*   **Expected Response**: `201 Created` with Definition `id`.

---

## 11. Scale Features
Verify Salary Advances and Earned Wage Access (EWA).
*   **Source File**: [scale_features.py](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/v1/routers/scale_features.py)

### Step 1: Submit Salary Advance Request
*   **HTTP Method**: `POST`
*   **Path**: `/api/v1/scale-features/advances`
*   **JSON Payload** (Replace `<EMPLOYEE_UUID>`):
    ```json
    {
      "employee_id": "<EMPLOYEE_UUID>",
      "requested_amount": "15000.00",
      "reason_for_request": "Emergency home repairs.",
      "repayment_term_months": 3
    }
    ```
*   **Expected Response**: `201 Created` with status `Pending`.
