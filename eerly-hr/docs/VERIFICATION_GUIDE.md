# Eerly HR — Full Module Verification Guide

This guide walks you through checking the entire Eerly HR standalone module step by step, end to end—from a cold start to confirming that every major security, multi-tenancy, and AI guarantee of the system holds. 

---

## 1. Prerequisites

Before starting, ensure your local development environment has the following tools installed and configured:

1. **`uv`**: A fast, modern Python package installer and runner. Check version using:
   ```bash
   # Run from any terminal
   uv --version
   ```
2. **Docker & Docker Compose**: Used to run databases, caches, and vector stores. Check version using:
   ```bash
   # Run from any terminal
   docker --version
   docker compose version
   ```
3. **`psql`**: The PostgreSQL interactive terminal command-line tool. Check installation using:
   ```bash
   # Run from any terminal
   psql --version
   ```
4. **Environment Configuration**: Check that the `.env` file exists in the repository root directory `eerly-hr/`. If it does not exist, copy it from the template:
   ```powershell
   # Run from eerly-hr/ repo root in PowerShell
   Copy-Item .env.example .env
   ```
   Verify that your `.env` contains local settings matching the database and cache ports (specifically port `5433` for PostgreSQL and port `6381` for Redis).

---

## 2. Boot the Stack

To start the infrastructure services, bring up the Docker Compose stack.

### Step 1: Start Container Services
Run the following command to boot the database, Redis cache, Qdrant vector database, and the FastAPI API server:
```bash
# Run from eerly-hr/ repo root
docker compose up -d
```

### Step 2: Confirm Container Status
Verify that all four containers are running and healthy:
```bash
# Run from eerly-hr/ repo root
docker ps
```

The output should list the following running services:
*   **`eerly-hr-db`**: Running on host port `5433` (mapped to container port `5432`).
*   **`eerly-hr-cache`**: Running on host port `6381` (mapped to container port `6379`).
*   **`eerly-hr-qdrant`**: Running on host port `6334` (mapped to container port `6333`).
*   **`eerly-hr-api`**: Running on host port `8060` (mapped to container port `8060`).

> [!NOTE]
> Port `8000` is reserved for other projects and is **not** used by the Eerly HR stack.

### Step 3: Check API Server Logs
Ensure the API service booted successfully and is running:
```bash
# Run from eerly-hr/ repo root
docker compose logs api
```
Expected logs should show the Aegra scheduler loop starting and Uvicorn running on port `8060`:
```text
eerly-hr-api | INFO:     Started server process [1]
eerly-hr-api | INFO:     Waiting for application startup.
eerly-hr-api | INFO:     Aegra background scheduler loop starting...
eerly-hr-api | INFO:     Uvicorn running on http://0.0.0.0:8060 (Press CTRL+C to quit)
```

---

## 3. Database Check

Ensure the PostgreSQL schema is properly initialized and current.

### Step 1: Run Alembic Migrations
Apply all schema changes up to the latest revision:
```bash
# Run from eerly-hr/ repo root
uv run alembic upgrade head
```
Expected output:
```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 060b92436493, initial_schema
INFO  [alembic.runtime.migration] Running upgrade 060b92436493 -> b7e4f9a21c03, add_audit_logs_actor_type
```

### Step 2: Check Current Revision
Confirm the database is at the latest revision:
```bash
# Run from eerly-hr/ repo root
uv run alembic current
```
Expected output:
```text
b7e4f9a21c03 (head)
```

### Step 3: Connect Directly and Inspect Schema
Verify tables were created inside Postgres using `psql`:
```bash
# Run from any terminal
psql -h 127.0.0.1 -p 5433 -U eerly_user -d eerly_hr
```
*When prompted, enter the password: `eerly_password`*

Inside the `psql` shell, execute:
```sql
\dt
```
Expected output list of tables:
```text
               List of relations
 Schema |        Name         | Type  |   Owner    
--------+---------------------+-------+------------
 public | alembic_version     | table | eerly_user
 public | assets              | table | eerly_user
 public | attendances         | table | eerly_user
 public | audit_logs          | table | eerly_user
 public | departments         | table | eerly_user
 public | designations        | table | eerly_user
 public | documents           | table | eerly_user
 public | employee_roles      | table | eerly_user
 public | employees           | table | eerly_user
 public | holidays            | table | eerly_user
 public | leaves              | table | eerly_user
 public | locations           | table | eerly_user
 public | notifications       | table | eerly_user
 public | organizations       | table | eerly_user
 public | payrolls            | table | eerly_user
 public | permissions         | table | eerly_user
 public | role_permissions    | table | eerly_user
 public | roles               | table | eerly_user
 public | shifts              | table | eerly_user
 public | training_enrollments| table | eerly_user
 public | trainings           | table | eerly_user
 public | performances        | table | eerly_user
(22 rows)
```
Type `\q` and press `Enter` to exit the Postgres client shell.

---

## 4. API Health Check

Verify the API endpoints are reachable and dependencies (Database and Redis) are reporting healthy.

### Step 1: Check Liveness
Verify that the FastAPI API process is active:
```bash
# Run from any terminal
curl -X GET http://127.0.0.1:8060/api/v1/health/liveness
```
Expected JSON response:
```json
{
  "status": "alive"
}
```

### Step 2: Check Readiness
Verify that PostgreSQL and Redis are both reachable by the API server:
```bash
# Run from any terminal
curl -X GET http://127.0.0.1:8060/api/v1/health/readiness
```
Expected JSON response (Success):
```json
{
  "status": "ready",
  "database_connected": true,
  "redis_connected": true
}
```

If the Database is offline, the endpoint will respond with `503 Service Unavailable`:
```json
{
  "detail": {
    "status": "unavailable",
    "database_connected": false,
    "redis_connected": true
  }
}
```

### Step 3: Swagger UI Verification
Open a web browser and navigate to `http://127.0.0.1:8060/docs`. Confirm that the page loads the interactive OpenAPI documentation with the title **"Eerly HR Standalone ERP API"**.

---

## 5. Auth & Bootstrap Check

Eerly HR features an automatic bootstrapping mechanism. If the `employees` table is completely empty, the very first login request will seed a default Organization ("Eerly Org"), Role ("Administrator"), all basic permissions, and a default Admin Employee (`admin@eerly.hr` with password `admin_password`), and then immediately return a JWT token.

### Step 1: Trigger Bootstrap and Login
Send the initial login request to bootstrap the system:
```bash
# Run from any terminal
curl -X POST http://127.0.0.1:8060/api/v1/auth/login \
     -H "Content-Type: application/json" \
     -d "{\"email\": \"admin@eerly.hr\", \"password\": \"admin_password\"}"
```
Expected JSON response:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI4YmZhMTdjMy0zODBkLTQwNzgtYTI4YS01OTQyNGM1NWEyOTgiLCJvcmdfaWQiOiIyMjIyMjIyMi0yMjIyLTIyMjItMjIyMi0yMjIyMjIyMjIyMjIifQ.abc123xyz...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

> [!IMPORTANT]
> Copy the entire `access_token` string value from the response (excluding the quotes). For all subsequent requests in this guide, replace the placeholder `<TOKEN_1>` with this copied string value.

### Step 2: Test Authenticated Request
Run a GET request to verify the token grants access to protected endpoints:
```bash
# Run from any terminal (replace <TOKEN_1> with your copied access_token)
curl -X GET http://127.0.0.1:8060/api/v1/employees \
     -H "Authorization: Bearer <TOKEN_1>"
```
Expected JSON response (lists the single bootstrapped Admin Employee):
```json
{
  "items": [
    {
      "id": "e9b5f5cc-c7a6-4ef3-b452-e9185a43bfa9",
      "email": "admin@eerly.hr",
      "first_name": "Admin",
      "last_name": "User",
      "is_active": true,
      "organization_id": "8bfa17c3-380d-4078-a28a-59424c55a298",
      ...
    }
  ],
  "total": 1,
  "page": 1,
  "limit": 50
}
```

### Step 3: Test Unauthenticated / Invalid Authentication Errors
To ensure the auth barrier is working, perform requests with missing or wrong tokens:

*   **Missing Token Check**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/employees
    ```
    Expected HTTP Status: `401 Unauthorized`
    Expected response:
    ```json
    {
      "detail": "Not authenticated"
    }
    ```

*   **Invalid Token Check**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/employees \
         -H "Authorization: Bearer invalid_jwt_string"
    ```
    Expected HTTP Status: `401 Unauthorized`
    Expected response:
    ```json
    {
      "detail": "Could not validate credentials"
    }
    ```

### Step 4: Swagger UI Authorization Alternative
1. Open `http://127.0.0.1:8060/docs`.
2. Click the green **"Authorize"** button at the top right.
3. In the popup dialog, paste your raw `access_token` into the **Value** field and click **"Authorize"**.
4. Scroll to `GET /api/v1/employees`, click **"Try it out"**, then **"Execute"**. The response should match Step 2.

---

## 6. Core Entity CRUD Check

Let's test creating, listing, and retrieving core entities sequentially to confirm they are correctly persisting to PostgreSQL.

### A. Location CRUD

1.  **Create Location**:
    ```bash
    # Run from any terminal
    curl -X POST http://127.0.0.1:8060/api/v1/locations \
         -H "Authorization: Bearer <TOKEN_1>" \
         -H "Content-Type: application/json" \
         -d "{\"name\": \"London HQ\", \"address\": \"123 Kingsway, London\"}"
    ```
    Expected response:
    ```json
    {
      "id": "8482f5b4-d54e-4f38-bc0e-0d12797e85c2",
      "name": "London HQ",
      "address": "123 Kingsway, London",
      "organization_id": "8bfa17c3-380d-4078-a28a-59424c55a298",
      "version": 1,
      "is_deleted": false
    }
    ```
    *(Copy the returned location `"id"` to replace `<LOCATION_ID>` below)*

2.  **List Locations**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/locations \
         -H "Authorization: Bearer <TOKEN_1>"
    ```
    Expected response: Contains the "London HQ" object inside `"items"`.

3.  **Fetch Location by ID**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/locations/<LOCATION_ID> \
         -H "Authorization: Bearer <TOKEN_1>"
    ```
    Expected response: Returns the single location record.

4.  **Postgres Verification**:
    ```bash
    psql -h 127.0.0.1 -p 5433 -U eerly_user -d eerly_hr -c "SELECT name, address FROM locations;"
    ```
    Expected table row in terminal: `London HQ | 123 Kingsway, London`.

---

### B. Department CRUD

1.  **Create Department**:
    ```bash
    # Run from any terminal
    curl -X POST http://127.0.0.1:8060/api/v1/departments \
         -H "Authorization: Bearer <TOKEN_1>" \
         -H "Content-Type: application/json" \
         -d "{\"name\": \"Engineering\", \"manager_id\": null}"
    ```
    Expected response:
    ```json
    {
      "id": "6a9e144a-10f8-450f-90e9-b546e8c818b2",
      "name": "Engineering",
      "manager_id": null,
      "organization_id": "8bfa17c3-380d-4078-a28a-59424c55a298",
      "version": 1,
      "is_deleted": false
    }
    ```
    *(Copy the returned department `"id"` to replace `<DEPARTMENT_ID>` below)*

2.  **List Departments**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/departments \
         -H "Authorization: Bearer <TOKEN_1>"
    ```

3.  **Fetch Department by ID**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/departments/<DEPARTMENT_ID> \
         -H "Authorization: Bearer <TOKEN_1>"
    ```

4.  **Postgres Verification**:
    ```bash
    psql -h 127.0.0.1 -p 5433 -U eerly_user -d eerly_hr -c "SELECT name FROM departments;"
    ```
    Expected table row in terminal: `Engineering`.

---

### C. Employee CRUD

1.  **Create Employee**:
    ```bash
    # Run from any terminal (replace <DEPARTMENT_ID> and <LOCATION_ID>)
    curl -X POST http://127.0.0.1:8060/api/v1/employees \
         -H "Authorization: Bearer <TOKEN_1>" \
         -H "Content-Type: application/json" \
         -d "{\"email\": \"jane.doe@eerly.hr\", \"password_hash\": \"pbkdf2_sha256_mock_hash\", \"first_name\": \"Jane\", \"last_name\": \"Doe\", \"department_id\": \"<DEPARTMENT_ID>\", \"location_id\": \"<LOCATION_ID>\"}"
    ```
    Expected response:
    ```json
    {
      "id": "11a5f5cc-c7a6-4ef3-b452-e9185a43bfa9",
      "email": "jane.doe@eerly.hr",
      "first_name": "Jane",
      "last_name": "Doe",
      "department_id": "<DEPARTMENT_ID>",
      "location_id": "<LOCATION_ID>",
      "organization_id": "8bfa17c3-380d-4078-a28a-59424c55a298",
      "version": 1,
      "is_deleted": false
    }
    ```
    *(Copy the returned employee `"id"` to replace `<EMPLOYEE_ID>` below)*

2.  **List Employees**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/employees \
         -H "Authorization: Bearer <TOKEN_1>"
    ```

3.  **Fetch Employee by ID**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/employees/<EMPLOYEE_ID> \
         -H "Authorization: Bearer <TOKEN_1>"
    ```

4.  **Postgres Verification**:
    ```bash
    psql -h 127.0.0.1 -p 5433 -U eerly_user -d eerly_hr -c "SELECT email, first_name, last_name FROM employees WHERE email='jane.doe@eerly.hr';"
    ```
    Expected row: `jane.doe@eerly.hr | Jane | Doe`.

---

### D. Leave CRUD

1.  **Create Leave Request**:
    ```bash
    # Run from any terminal (replace <EMPLOYEE_ID> with the ID of Jane Doe created above)
    curl -X POST http://127.0.0.1:8060/api/v1/leaves \
         -H "Authorization: Bearer <TOKEN_1>" \
         -H "Content-Type: application/json" \
         -d "{\"employee_id\": \"<EMPLOYEE_ID>\", \"leave_type\": \"Annual\", \"start_date\": \"2026-08-01\", \"end_date\": \"2026-08-05\"}"
    ```
    Expected response:
    ```json
    {
      "id": "c7a8b94f-12e3-4f5a-8b9c-0d1e2f3a4b5c",
      "employee_id": "<EMPLOYEE_ID>",
      "leave_type": "Annual",
      "start_date": "2026-08-01",
      "end_date": "2026-08-05",
      "status": "Pending",
      "approved_by": null,
      "organization_id": "8bfa17c3-380d-4078-a28a-59424c55a298",
      "version": 1,
      "is_deleted": false
    }
    ```
    *(Copy the returned leave `"id"` to replace `<LEAVE_ID>` below)*

2.  **List Leaves**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/leaves \
         -H "Authorization: Bearer <TOKEN_1>"
    ```

3.  **Fetch Leave by ID**:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/leaves/<LEAVE_ID> \
         -H "Authorization: Bearer <TOKEN_1>"
    ```

4.  **Postgres Verification**:
    ```bash
    psql -h 127.0.0.1 -p 5433 -U eerly_user -d eerly_hr -c "SELECT leave_type, status FROM leaves;"
    ```
    Expected row: `Annual | Pending`.

---

## 7. Multi-Tenant Isolation Check

To prove tenant data isolation, we will configure a second organization directly in the database, fetch access tokens for both organizations, create unique data under each organization, and verify that cross-tenant access returns HTTP `404 Not Found`.

### Step 1: Create a Second Organization via SQL
Connect to the database:
```bash
psql -h 127.0.0.1 -p 5433 -U eerly_user -d eerly_hr
```
*Password: `eerly_password`*

Run the following SQL commands to insert `Second Tenant Corp` and seed an admin user:
```sql
-- 1. Create Organization 2
INSERT INTO organizations (id, name, subscription_plan, is_active, version, is_deleted) 
VALUES ('22222222-2222-2222-2222-222222222222', 'Second Tenant Corp', 'Enterprise', true, 1, false);

-- 2. Create Administrator Role for Organization 2
INSERT INTO roles (id, name, organization_id, version, is_deleted)
VALUES ('33333333-3333-3333-3333-333333333333', 'Administrator', '22222222-2222-2222-2222-222222222222', 1, false);

-- 3. Insert Permissions for Organization 2
INSERT INTO permissions (id, name, organization_id, version, is_deleted)
VALUES 
('44444444-4444-4444-4444-444444444401', 'employee:create', '22222222-2222-2222-2222-222222222222', 1, false),
('44444444-4444-4444-4444-444444444402', 'employee:read', '22222222-2222-2222-2222-222222222222', 1, false),
('44444444-4444-4444-4444-444444444403', 'employee:list', '22222222-2222-2222-2222-222222222222', 1, false),
('44444444-4444-4444-4444-444444444404', 'location:create', '22222222-2222-2222-2222-222222222222', 1, false),
('44444444-4444-4444-4444-444444444405', 'location:read', '22222222-2222-2222-2222-222222222222', 1, false),
('44444444-4444-4444-4444-444444444406', 'location:list', '22222222-2222-2222-2222-222222222222', 1, false);

-- 4. Associate Permissions to Role
INSERT INTO role_permissions (role_id, permission_id, organization_id)
VALUES 
('33333333-3333-3333-3333-333333333333', '44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222222'),
('33333333-3333-3333-3333-333333333333', '44444444-4444-4444-4444-444444444402', '22222222-2222-2222-2222-222222222222'),
('33333333-3333-3333-3333-333333333333', '44444444-4444-4444-4444-444444444403', '22222222-2222-2222-2222-222222222222'),
('33333333-3333-3333-3333-333333333333', '44444444-4444-4444-4444-444444444404', '22222222-2222-2222-2222-222222222222'),
('33333333-3333-3333-3333-333333333333', '44444444-4444-4444-4444-444444444405', '22222222-2222-2222-2222-222222222222'),
('33333333-3333-3333-3333-333333333333', '44444444-4444-4444-4444-444444444406', '22222222-2222-2222-2222-222222222222');

-- 5. Insert Admin Employee for Organization 2 (copying password_hash from admin@eerly.hr)
INSERT INTO employees (id, organization_id, email, password_hash, first_name, last_name, is_active, version, is_deleted)
VALUES ('55555555-5555-5555-5555-555555555555', '22222222-2222-2222-2222-222222222222', 'admin2@eerly.hr', '$2b$12$supersecretjwtkeyforlocaldevelopment123!', 'Tenant2', 'Admin', true, 1, false);

-- Update the password hash to match the exact same bcrypt string used by admin@eerly.hr
UPDATE employees SET password_hash = (SELECT password_hash FROM employees WHERE email='admin@eerly.hr') WHERE email='admin2@eerly.hr';

-- 6. Associate Employee with Administrator Role
INSERT INTO employee_roles (employee_id, role_id, organization_id)
VALUES ('55555555-5555-5555-5555-555555555555', '33333333-3333-3333-3333-333333333333', '22222222-2222-2222-2222-222222222222');
```
Type `\q` to exit Postgres.

### Step 2: Log in as Both Admins
*   **Admin 1 Login**:
    ```bash
    curl -X POST http://127.0.0.1:8060/api/v1/auth/login \
         -H "Content-Type: application/json" \
         -d "{\"email\": \"admin@eerly.hr\", \"password\": \"admin_password\"}"
    ```
    *(Store token as `<TOKEN_1>`)*

*   **Admin 2 Login**:
    ```bash
    curl -X POST http://127.0.0.1:8060/api/v1/auth/login \
         -H "Content-Type: application/json" \
         -d "{\"email\": \"admin2@eerly.hr\", \"password\": \"admin_password\"}"
    ```
    *(Store token as `<TOKEN_2>`)*

### Step 3: Create Locations under each Organization
*   **Create Location as Admin 1**:
    ```bash
    curl -X POST http://127.0.0.1:8060/api/v1/locations \
         -H "Authorization: Bearer <TOKEN_1>" \
         -H "Content-Type: application/json" \
         -d "{\"name\": \"Tenant 1 HQ\", \"address\": \"10 London Rd\"}"
    ```
    *(Let's assume the created Location ID is `LOC_1_UUID`)*

*   **Create Location as Admin 2**:
    ```bash
    curl -X POST http://127.0.0.1:8060/api/v1/locations \
         -H "Authorization: Bearer <TOKEN_2>" \
         -H "Content-Type: application/json" \
         -d "{\"name\": \"Tenant 2 HQ\", \"address\": \"20 Wall St\"}"
    ```
    *(Let's assume the created Location ID is `LOC_2_UUID`)*

### Step 4: Positive Isolation Check
*   List locations using `<TOKEN_1>`:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/locations -H "Authorization: Bearer <TOKEN_1>"
    ```
    Expected output: Contains `"Tenant 1 HQ"`. Does **NOT** contain `"Tenant 2 HQ"`.

*   List locations using `<TOKEN_2>`:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/locations -H "Authorization: Bearer <TOKEN_2>"
    ```
    Expected output: Contains `"Tenant 2 HQ"`. Does **NOT** contain `"Tenant 1 HQ"`.

### Step 5: Negative Isolation Check (Cross-Tenant Retrieval)
*   Fetch Location 2 using `<TOKEN_1>`:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/locations/<LOC_2_UUID> -H "Authorization: Bearer <TOKEN_1>"
    ```
    Expected HTTP Status: `404 Not Found`
    Expected Response: `{"detail": "Location not found"}`

*   Fetch Location 1 using `<TOKEN_2>`:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/locations/<LOC_1_UUID> -H "Authorization: Bearer <TOKEN_2>"
    ```
    Expected HTTP Status: `404 Not Found`
    Expected Response: `{"detail": "Location not found"}`

*Note: You can also verify this visually by opening two different private browser windows at `desktop/eerly_hr.html` and logging into different accounts.*

---

## 8. Background Jobs / Aegra Check

The Aegra scheduler loop runs automatically on application startup. You can trigger jobs manually via API and verify concurrency and logging.

### Step 1: Manually Trigger a Job
Trigger the attendance reconciliation job:
```bash
# Run from any terminal
curl -X POST http://127.0.0.1:8060/api/v1/system/jobs/reconcile_attendance/trigger \
     -H "Authorization: Bearer <TOKEN_1>"
```
Expected JSON Response:
```json
{
  "status": "success",
  "count": 0
}
```

### Step 2: Verify Lock/Concurrency Control
Immediately invoke the same trigger command again:
```bash
curl -X POST http://127.0.0.1:8060/api/v1/system/jobs/reconcile_attendance/trigger \
     -H "Authorization: Bearer <TOKEN_1>"
```
Expected HTTP Status: `409 Conflict`
Expected JSON Response:
```json
{
  "detail": "Job 'reconcile_attendance' skipped: lock is already held."
}
```
*(This confirms that Redis locks the process for 5 minutes, preventing dual-triggering)*

### Step 3: Check Audit Logs
Verify that the job completion was logged in Postgres:
```bash
psql -h 127.0.0.1 -p 5433 -U eerly_user -d eerly_hr -c "SELECT action, entity_name, new_values FROM audit_logs WHERE action LIKE 'JOB_RUN_%' ORDER BY created_at DESC LIMIT 1;"
```
Expected Output:
```text
                  action                 |   entity_name   |                new_values                 
-----------------------------------------+-----------------+-------------------------------------------
 JOB_RUN_ATTENDANCE_RECONCILE_SUCCESS    | SchedulerJob    | {"job": "reconcile_attendance", "count": 0}
```

---

## 9. AI Layer / Qdrant Check

Verify that Qdrant is connected and conversation history is successfully being indexed and retrieved semantically.

### Step 1: Confirm Qdrant is Ready
Check Qdrant's REST health check:
```bash
curl -X GET http://127.0.0.1:6334/readyz
```
Expected output: `ok`

Retrieve the collections configuration:
```bash
curl -X GET http://127.0.0.1:6334/collections
```
Expected output:
```json
{
  "result": {
    "collections": [
      {
        "name": "conversation_memory"
      }
    ]
  },
  "status": "ok",
  "time": 0.0001
}
```

### Step 2: Query the Aegra AI Agent (First Query)
Ask the ReAct agent to create a department named "AI Research":
```bash
# Run from any terminal
curl -X POST http://127.0.0.1:8060/api/v1/ai/query \
     -H "Authorization: Bearer <TOKEN_1>" \
     -H "Content-Type: application/json" \
     -d "{\"query\": \"create department \\\"AI Research\\\"\"}"
```
Expected response:
```json
{
  "query": "create department \"AI Research\"",
  "intent": "department_create",
  "entities": {
    "name": "AI Research"
  },
  "status": "Created department 'AI Research' successfully.",
  "response_data": {
    "id": "e44d32a9-0d12-4f38-9abc-0d123456789a",
    "name": "AI Research",
    "organization_id": "8bfa17c3-380d-4078-a28a-59424c55a298",
    ...
  },
  "past_memories_found": []
}
```

### Step 3: Query the Aegra AI Agent (Confirm Semantic Retrieval)
Send a second question related to your previous request to check memory recall:
```bash
curl -X POST http://127.0.0.1:8060/api/v1/ai/query \
     -H "Authorization: Bearer <TOKEN_1>" \
     -H "Content-Type: application/json" \
     -d "{\"query\": \"Tell me about AI Research department\"}"
```
Expected response (confirming memory was read from Qdrant):
```json
{
  "query": "Tell me about AI Research department",
  "intent": "unknown",
  "entities": {},
  "status": "Unknown intent.",
  "response_data": null,
  "past_memories_found": [
    "create department \"AI Research\""
  ]
}
```
*(If the vector memory is falling back to in-memory due to a network disconnect, API logs will display a fallback warning: `Failed to connect to remote Qdrant database... Falling back to in-memory store.`)*

---

## 10. Security & Permissions Check

Ensure RBAC, Field-Level Security, and Record-Level Security are correctly enforced.

### A. RBAC & Entitlement Gate Check
Attempt to process payroll using `admin@eerly.hr` credentials.
```bash
# Run from any terminal
curl -X POST http://127.0.0.1:8060/api/v1/example/payroll/process \
     -H "Authorization: Bearer <TOKEN_1>"
```
Expected Response:
*   **If subscriber plan contains the entitlement**:
    ```json
    {
      "status": "success",
      "message": "Payroll process triggered successfully.",
      "operator": "admin@eerly.hr"
    }
    ```
*   **If user lacks the permission**:
    ```json
    {
      "detail": "Access denied: Requires permission 'payroll:process'"
    }
    ```

### B. Machine-to-Machine (M2M) API Key Check
Synchronize with Eerly Studio using the API Key configured in `.env`:
```bash
# Run from any terminal
curl -X GET http://127.0.0.1:8060/api/v1/example/m2m/sync \
     -H "X-API-Key: m2m_key_a8d7e9b6c5f4e3d2c1"
```
Expected response:
```json
{
  "status": "success",
  "message": "M2M integration authentication successful. Synchronization in progress."
}
```

If the API key is incorrect:
```bash
curl -X GET http://127.0.0.1:8060/api/v1/example/m2m/sync \
     -H "X-API-Key: wrong_secret_key"
```
Expected response: `401 Unauthorized` (`{"detail": "Invalid M2M API Key"}`).

### C. Field-Level Security (Data Masking)
Secure endpoints mask fields like salary and financial details from unauthorized viewers.

*   **As Administrator (Possesses `employee:view_sensitive` permission)**:
    ```bash
    # Replace <EMPLOYEE_ID> with Jane Doe's ID from Section 6
    curl -X GET http://127.0.0.1:8060/api/v1/example/employees/<EMPLOYEE_ID> \
         -H "Authorization: Bearer <TOKEN_1>"
    ```
    Expected Response:
    ```json
    {
      "id": "<EMPLOYEE_ID>",
      "first_name": "Jane",
      "last_name": "Doe",
      "email": "jane.doe@eerly.hr",
      "basic_salary": "8500.00",
      "bank_account": "GB12BARC20000012345678"
    }
    ```

*   **As the Employee (Does NOT possess `employee:view_sensitive` permission)**:
    If an employee without `employee:view_sensitive` permissions accesses this endpoint, the fields must return masked values:
    ```json
    {
      "id": "<EMPLOYEE_ID>",
      "first_name": "Jane",
      "last_name": "Doe",
      "email": "jane.doe@eerly.hr",
      "basic_salary": "[MASKED / HIDDEN]",
      "bank_account": "[MASKED / HIDDEN]"
    }
    ```

### D. Record-Level Security (RLS)
RLS restricts access to profile records (Employees can view themselves, managers can view reports, but cross-profile views are blocked).

*   Create two standard employees (Employee A and Employee B) under Organization 1.
*   Authenticate as Employee A and query Employee B's record:
    ```bash
    curl -X GET http://127.0.0.1:8060/api/v1/example/employees/<EMPLOYEE_B_ID> \
         -H "Authorization: Bearer <TOKEN_EMPLOYEE_A>"
    ```
    Expected HTTP Status: `403 Forbidden`
    Expected Response:
    ```json
    {
      "detail": "Access Denied: You do not have permission to access this employee record."
    }
    ```

### E. Document Management (Module 1/9)
The document management module adds a first-class employee vault with versioning, expiry alerts, confidentiality tiers, policy acknowledgments, and access logging.

1. **Verify Versioning:**
   - Upload a new version to `/api/v1/documents/{document_id}/versions` with `file_path`.
   - List versions at `/api/v1/documents/{document_id}/versions` to verify both the original and new versions exist.

2. **Verify Confidentiality Tiers:**
   - Create a restricted document for Employee A.
   - Fetch the document as Employee A (Success, `200`).
   - Fetch the document as Employee B (Failure, `404`).
   - Fetch the document as Admin (Success, `200`).

3. **Verify Expiry Alerts:**
   - Set a document expiry date within 30 days.
   - Trigger the system task:
     ```bash
     curl -X POST http://127.0.0.1:8060/api/v1/system/jobs/check_document_expiries/trigger \
          -H "Authorization: Bearer <ADMIN_TOKEN>"
     ```
   - Query the database to verify the alert is stored in `hr_document_expiry_alerts`.

4. **Verify Policy Acknowledgment:**
   - Call `/api/v1/documents/{document_id}/acknowledge` as the employee.
   - Call `/api/v1/documents/{document_id}/acknowledgments` as the Admin to verify status.

### F. Travel & Expense Management (Module 2/9)
The travel and expense module implements requests, expense claims with multi-currency lines, receipt attachments, duplicate claim detection, per-diem limits checks, and Aegra scheduler reminders.

1. **Verify Travel Approval Workflow:**
   - Create a travel request as an employee (`POST /api/v1/travel/requests`).
   - Approve the travel request as a manager (`POST /api/v1/travel/requests/{id}/approve`).

2. **Verify Expense Claims & Policy Flags:**
   - Create an expense claim with multiple line items (`POST /api/v1/expenses/claims`).
   - Verify that policy violation flags (e.g., `over_limit` or `missing_receipt`) are generated automatically in `hr_expense_policy_flags`.
   - Submit an identical claim and verify that the `possible_duplicate` flag is raised.

3. **Verify Expense Approval Chain:**
   - Approve the claim as a manager (`POST /api/v1/expenses/claims/{id}/approve`).
   - Approve the claim as finance/admin (`POST /api/v1/expenses/claims/{id}/finance-approve`).
   - Reimburse the claim (`POST /api/v1/expenses/claims/{id}/reimburse`).

4. **Verify Corporate Card Matching:**
   - Create a card transaction (`POST /api/v1/expenses/cards/transactions`).
   - Match the card transaction to the claim (`POST /api/v1/expenses/cards/transactions/{id}/match`).

5. **Verify Background Reminders:**
   - Trigger the reminder task (`POST /api/v1/system/jobs/expense_approval_reminder/trigger`).
   - Confirm a notification is generated for the approver.

### G. Payroll Engine (Module 3/9)
The Payroll Engine implements versioned salary structures, statutory deduction rules (PF, ESI, TDS), garnishment rules, compensation revisions with workflow scheduling, and reprocess run policies.

1. **Verify Salary Structures & Compensation Revisions:**
   - Propose a compensation revision (`POST /api/v1/payroll/compensation-revisions`) pointing to a newly created salary structure (`POST /api/v1/payroll/salary-structures`) with future effective date.
   - Verify status is `Pending`.
   - Approve the revision (`POST /api/v1/payroll/compensation-revisions/{id}/approve`).

2. **Verify Payroll Run & Math Calculations:**
   - Run payroll (`POST /api/v1/payroll/runs`) for period prior to revision's effective date and verify old salary structure gross is calculated.
   - Run payroll for period matching revision's effective date and verify new salary structure gross is applied.
   - Verify PF (12% of basic), ESI (0.75% of gross if <= 21,000 INR), TDS (progressive annual income slabs), and garnishments (deductions up to gross) are calculated accurately in the payslips.

3. **Verify Reprocess Idempotency Policy:**
   - Trigger the payroll run for the same period again without `reprocess` (fails with `409 Conflict`).
   - Trigger with `reprocess=true` (succeeds, soft-deletes prior run and payslips).

4. **Verify Access Isolation & RBAC:**
   - Regular employee requests their own salary structure (succeeds, `200`).
   - Regular employee requests another's structure (fails, `403`).
   - Cross-tenant admin requests an Acme Corp payslip (fails, `404`).

5. **Verify Audit Trail:**
     - Verify `VIEW_SALARY_STRUCTURE` and `VIEW_PAYSLIP` are logged to audit entries on read actions.

6. **Verify Aegra Reminder Scheduler:**
   - Trigger the background job manually (`POST /api/v1/system/jobs/payroll_run_reminder/trigger`).


## 10.Y. Recruiting / ATS (Module 4/9)

Validate the recruiting pipeline, scorecard isolation, candidate onboarding, referral loops, and background jobs.

1. **Verify Job Requisition & Posting Workflow:**
   - Create a requisition as a Recruiter (`POST /api/v1/recruiting/requisitions`). Verify status is `Pending`.
   - Try to approve as Recruiter (fails with `403`). Approve as Administrator (`POST /api/v1/recruiting/requisitions/{id}/approve`).
   - Create a job posting linked to this requisition (`POST /api/v1/recruiting/postings`).

2. **Verify Referrals & Auto-Seeded Pipeline:**
   - Submit a referral as a standard Employee (`POST /api/v1/recruiting/referrals`).
   - Verify candidate is created with `referrer_id` and status `Pending` for referral bonus.
   - Verify pipeline stages are auto-seeded on first query (`GET /api/v1/recruiting/stages`).

3. **Verify Interview Scorecard Isolation:**
   - Move candidate to `Interview` stage (`POST /api/v1/recruiting/candidates/{id}/move`).
   - Schedule two interviews, one with recruiter, one with a standard employee.
   - Submit scorecards for both interviews.
   - Verify standard employee interviewer is restricted from viewing the other interviewer's scorecard before decision (`GET /api/v1/recruiting/scorecards` returns only own scorecard).
   - Move candidate to `Offer` stage (decision stage). Verify other interviewer's scorecard is now visible retroactively.

4. **Verify Offer & Onboarding (Conversion):**
   - Create an offer for the candidate (`POST /api/v1/recruiting/offers`).
   - Transition status to `Sent` then `Accepted` (`POST /api/v1/recruiting/offers/{id}/transition`).
   - Convert candidate to Employee (`POST /api/v1/recruiting/candidates/{id}/convert`).
   - Verify candidate's stage is now `Hired`, and a core Employee record is created with name, email, department, and designation matching the job posting.

5. **Verify Aegra Scheduler Background Jobs:**
   - Inject a stale candidate (entered stage >14 days ago) and run candidate reminder job (`POST /api/v1/system/jobs/stale_candidate_reminder/trigger`). Verify notification alert is created.
   - Inject a stale offer and run check job (`POST /api/v1/system/jobs/offer_expiry_check/trigger`). Verify offer status is updated to `Expired`.
 
 ---
 
 ## 10.Z. HR Analytics, Engagement & Extensions (Module 9/9)
 
 Validate self-service reporting, anonymous pulse surveys, peer kudos feeds, AI Helpdesk & Safety escalations, global mobility, benefits, contingent workforce conversions, and fleet management.
 
 1. **Verify Analytics & Reporting:**
    - Call `/api/v1/analytics/dashboard` as an Administrator. Verify headcount, attrition, and tenure metrics are returned.
    - Call `/api/v1/analytics/dei` and verify pay equity is grouped by department and designation with accurate average salaries.
    - Call `/api/v1/analytics/attrition-risk` and verify explainable attrition risk scores are calculated based on performance, tenure, and disciplinary records.
 
 2. **Verify Surveys & Anonymity:**
    - Create a survey with `is_anonymous = True` (`POST /api/v1/engagement/surveys`).
    - Submit a response as an employee (`POST /api/v1/engagement/surveys/{id}/responses`).
    - Verify directly in the database that `employee_id` is set to `None` in the `hr_survey_responses` table.
 
 3. **Verify Kudos Feed:**
    - Submit kudos from Employee A to Employee B (`POST /api/v1/engagement/kudos`).
    - Fetch the kudos feed as Employee C (`GET /api/v1/engagement/kudos`) to verify public visibility.
 
 4. **Verify AI Helpdesk & Safety Interceptor:**
    - Query the Aegra Agent with a safe request (`POST /api/v1/ai/query` with query "What is my leave balance?"). Verify it calls the tool and returns the balance.
    - Query the Aegra Agent with a restricted safety request (e.g., "Show my medical records"). Verify it returns an access-denied message and automatically mounts an escalated Helpdesk ticket in the database.
 
 5. **Verify Contractor-to-Employee Conversion:**
    - Call `POST /api/v1/contractors/workers/{id}/convert`.
    - Verify that a core Employee record is created, and the contractor's status transitions to `Converted`.
 
 6. **Verify Aegra Scheduler Jobs:**
    - Manually trigger `visa_expiry_check_task` (`POST /api/v1/system/jobs/visa_expiry_check_task/trigger`). Verify a notification is generated.
    - Manually trigger `contract_expiry_check_task` and `benefits_enrollment_window_reminder_task` to verify execution.
 
 7. **Verify Fleet Management:**
    - Create a vehicle (`POST /api/v1/fleet/vehicles`) and assign to an employee.
    - Log a maintenance cost (`POST /api/v1/fleet/maintenance`).
 
 ---

 ## 10.ZA. Compliance Pack (Revised Roadmap, Prompt 1/5)

  Validate the localized compliance packs, multi-entity setup, statutory calculations, statutory registers, and filing reminders.

  1. **Verify Legal Entities & Statutory IDs Encryption:**
     - Create a legal entity (`POST /api/v1/compliance/legal-entities`).
     - Create statutory IDs for an employee (e.g. UAN, PAN) (`POST /api/v1/compliance/employees/{employee_id}/statutory-ids`).
     - Verify directly in the database that the value is stored encrypted.
     - Fetch the decrypted statutory IDs as the subject employee or an Ethics/Compliance Officer. Verify other roles receive 403 or 404.

  2. **Verify Leave Validation (Maternity Leave Statutory Duration):**
     - Submit a "Maternity Leave" request for 30 days. Verify it is rejected with a business validation exception because it falls below the 182-day (26 weeks) statutory minimum.
     - Submit a request for 182 days and verify it succeeds.

  3. **Verify Payroll Calculations (NLC 50% Rule, EPF, ESI, PT, TDS, Bonus, Gratuity, LWF):**
     - Run payroll for Acme Corp (India) for `2026-07`.
     - Verify the payslip calculations match statutory formulas:
       - **50% basic rule:** If allowances exceed 50% of gross, basic salary is adjusted upwards.
       - **EPF:** 12% employer and employee share.
       - **ESI:** 0.75% employee and 3.25% employer share if gross pay <= 21,000 INR.
       - **PT:** Maharashtra (200 INR) vs Karnataka (200 INR) PT based on employee work location.
       - **TDS:** Progressive tax calculation.
       - **Bonus & Gratuity Accruals:** Accrued correctly.
       - **LWF:** Correct state deduction.

  4. **Verify Statutory Registers:**
     - Fetch the Wage Register (`GET /api/v1/compliance/registers/wage?pay_period=2026-07`).
     - Fetch the Attendance Register (`GET /api/v1/compliance/registers/attendance?pay_period=2026-07`).
     - Fetch the EPF Register (`GET /api/v1/compliance/registers/epf?pay_period=2026-07`).

  5. **Verify Offboarding Gratuity separation trigger:**
     - Complete all offboarding clearance tasks for an employee who has been with the company for 5+ years.
     - Verify the offboarding completion event logs the Gratuity Act payout in the audit trail.

  6. **Verify Aegra Scheduler Filing Reminders:**
     - Manually trigger `statutory_filing_reminder_task` (`POST /api/v1/system/jobs/statutory_filing_reminder_task/trigger`).
     - Verify that upcoming filing reminders are sent to all Administrators and Ethics/Compliance Officers.

  ---

  ## 10.ZB. India Compliance Depth & Talent Lifecycle (Revised Roadmap, Prompt 2/5)

  Validate the POSH case management, CLRA contract worker tracking, DPDP Act consent workflows, Job Architecture, Skills Taxonomy, and Background Verification (BGV) checks.

  1. **Verify POSH Complaints RLS & Assigned Committee Members:**
     - File a POSH complaint (`POST /api/v1/compliance/posh/complaints`).
     - Link committee members to the complaint (`POST /api/v1/compliance/posh/complaints/{id}/assign`).
     - Fetch the POSH complaint as one of the assigned committee members or an Ethics/Compliance Officer. Verify it succeeds.
     - Attempt to fetch it as the respondent's manager (who is not on the committee). Verify it yields 404.

  2. **Verify POSH Inquiry 90-day Deadline Aegra Task:**
     - Manually trigger `posh_inquiry_deadline_reminder_task` (`POST /api/v1/system/jobs/posh_inquiry_deadline_reminder_task/trigger`).
     - Verify that notifications are sent to the assigned committee members and Ethics/Compliance Officers.

  3. **Verify CLRA Applicability threshold flag:**
     - Add CLRA engagements (`POST /api/v1/compliance/clra/engagements`).
     - Query applicability (`GET /api/v1/compliance/clra/engagements` or check computed flag). Verify that if total workers count >= 20, it is flagged as CLRA-applicable.

  4. **Verify DPDP Consent Records & Withdrawal:**
     - Log a DPDP consent record for an employee (`POST /api/v1/compliance/dpdp/consents`).
     - Withdraw the consent (`POST /api/v1/compliance/dpdp/consents/{id}/withdraw`).
     - Verify that `withdrawn_at` is set to the current timestamp in the database, but the record itself remains intact (not deleted).

  5. **Verify Job Requisition Linkage & Conversion:**
     - Create a job requisition referencing a job grade and required skills from the taxonomy (`POST /api/v1/recruiting/requisitions`).
     - Transition a candidate to an accepted offer with `work_location` and `legal_entity_id` set.
     - Convert the candidate to an employee (`POST /api/v1/recruiting/candidates/{id}/convert`).
     - Verify that the resulting Employee record inherits the correct `work_location`, `legal_entity_id`, `job_grade_id`, and `job_family_id`.

  6. **Verify Background Verification Check (BGV) & Need-to-Know Privacy:**
     - Create a BGV check for an employee (`POST /api/v1/compliance/bgv/checks`).
     - Fetch the BGV check as the subject employee or a Recruiter. Verify it succeeds.
     - Attempt to fetch it as a peer. Verify it yields 404.

  ---

---

## 11. Final Pass/Fail Checklist

Use this checklist during verification runs. Mark each row as **Pass** or **Fail** after executing the steps.

| Step | Section / Test | Expected Outcome | Verification Command | Pass / Fail |
|---|---|---|---|---|
| **1** | Prerequisites | `uv`, Docker, `psql` are installed. `.env` file matches example. | `uv --version`, `docker ps`, check `.env` | |
| **2** | Stack boot | 4 containers running. Logs show lifespan loop active. | `docker compose up -d`, `docker ps` | |
| **3** | Database check | Migrations applied (`f5c0f26f54d7`). 34 tables listable. | `uv run alembic current`, `\dt` in `psql` | |
| **4** | API Health check | `/liveness` is `alive`. `/readiness` is `ready`. Swagger loads. | `curl` health endpoints, check `/docs` | |
| **5** | Auth & Bootstrap | First login seeds DB and returns bearer JWT. Unauthorized yields 401. | `POST /api/v1/auth/login` | |
| **6.A**| Location CRUD | Location created, returned, listable, and exists in DB. | `POST/GET /api/v1/locations`, SQL check | |
| **6.B**| Department CRUD | Department created, listable, and exists in DB. | `POST/GET /api/v1/departments`, SQL check | |
| **6.C**| Employee CRUD | Employee created, listable, and exists in DB. | `POST/GET /api/v1/employees`, SQL check | |
| **6.D**| Leave CRUD | Leave request initialized in `Pending` state. | `POST/GET /api/v1/leaves`, SQL check | |
| **7** | Tenant Isolation | Organization 1 cannot query Organization 2 data (returns 404). | Cross-tenant GET requests | |
| **8** | Background Jobs | Job runs successfully once. Second run returns 409 (locked). | `POST /system/jobs/reconcile_attendance/trigger` | |
| **9** | AI & Qdrant | Natural language query routes, inserts, and reads semantic memory. | `POST /api/v1/ai/query` twice | |
| **10.A**| RBAC checks | Invalid permissions return 403. Valid permissions return 200. | `POST /example/payroll/process` | |
| **10.B**| M2M checks | Valid M2M key returns 200. Invalid M2M key returns 401. | `GET /example/m2m/sync` | |
| **10.C**| Field Masking | Sensitive columns masked unless viewer has permission. | `GET /example/employees/{id}` | |
| **10.D**| Record Security | Unauthorized user view on another profile returns 403. | `GET /example/employees/{other_id}` | |
| **10.E**| Document Versioning | Initial upload (v1) and version increment (v2) are retrievable. | E2E python validation client | |
| **10.F**| Expiry Alerts Scheduler | Documents expiring <= 30 days trigger alerts with `actor_type=system` | `/system/jobs/check_document_expiries/trigger` | |
| **10.G**| Document Confidentiality | Restricted doc yields 200 for owner/admin, 404 for others. | E2E python validation client | |
| **10.H**| Document Tenant Isolation | Cross-tenant document access yields 404. | E2E python validation client | |
| **10.I**| Policy Acknowledgment | Employee can acknowledge policy. Admin lists status. | `/acknowledge` and `/acknowledgments` | |
| **10.J**| Access Log Audit | Document view/download creates a row in `hr_document_access_logs`. | SQL check on access logs | |
| **10.K**| Travel Workflow | Travel request created as Pending, Manager approval changes it to Approved. | E2E python validation client | |
| **10.L**| Expense Policy Flags | Meals over per-diem triggers `over_limit`; >$50 no receipt triggers `missing_receipt`. | E2E python validation client | |
| **10.M**| Duplicate Expense Flag | Identical category, amount, date +/- 2 days triggers `possible_duplicate`. | E2E python validation client | |
| **10.N**| Expense Approval Chain | Claims transition Pending -> Approved -> Finance-Approved -> Reimbursed. Manager cannot finance-approve. | E2E python validation client | |
| **10.O**| Card Transaction Matching | Corporate card charge matched to reimbursed claim. | E2E python validation client | |
| **10.P**| Expense Tenant Isolation | Cross-tenant travel request or claim access yields 404. | E2E python validation client | |
| **10.Q**| Expense Reminder Job | Claims pending > 3 days trigger reminders to approvers with `actor_type=system` | `/system/jobs/expense_approval_reminder/trigger` | |
| **10.R**| Payroll Revision Scheduling | Pending revision is ignored. Eagerly resolves to new structure only when approved and effective. | E2E python validation client | |
| **10.S**| Payroll Run Deductions | Math check: PF (12%), ESI (0.75% under 21k limit), TDS (projection slabs) are correct. | E2E python validation client | |
| **10.T**| Payroll Run Garnishments | Math check: Garnishments deduct correctly up to gross pay. | E2E python validation client | |
| **10.U**| Reprocess Run Idempotency | Duplicate run yields 409 Conflict. Run with `reprocess=true` soft-deletes prior run/payslips and succeeds. | E2E python validation client | |
| **10.V**| Payroll Access Isolation | Regular employee fetches own structure (200), fetches another's (403). Cross-tenant fetches yield 404. | E2E python validation client | |
| **10.W**| Payroll Audit Logs | Successful read of salary structure or payslip creates VIEW_SALARY_STRUCTURE and VIEW_PAYSLIP entries. | E2E python validation client | |
| **10.X**| Payroll Scheduler reminder | Aegra task run creates system audit entries. | `/system/jobs/payroll_run_reminder/trigger` | |
| **10.Y**| ATS Requisition Approval | Admin approves requisition. Recruiter approve returns 403. | `POST /recruiting/requisitions/{id}/approve` | |
| **10.Z**| ATS Scorecard Isolation | Interviewers cannot see other's scorecards until Offer/Hired/Rejected stage. | `GET /recruiting/scorecards` | |
| **10.AA**| ATS Hire Conversion | Candidate is converted to core Employee record, stage moves to Hired. | `POST /recruiting/candidates/{id}/convert` | |
| **10.AB**| ATS Referral Portal | Employee refers candidate. Referrer tracks bonus, sees status but not details. | `POST/GET /recruiting/referrals` | |
| **10.AC**| ATS Background Reminders | 14-day stale candidate alerts & offer expiry check trigger successfully. | `/system/jobs/stale_candidate_reminder/trigger` | |
| **10.AD**| ATS Tenant Isolation | Organization 1 cannot see Job postings/requisitions/candidates of Org 2. | Cross-tenant REST queries | |
| **10.AE**| Onboarding task completion | New hire completes tasks, instance transitions to Completed. | E2E onboarding validation | |
| **10.AF**| Onboarding conversion trigger | Candidate conversion auto-instantiates onboarding workflow. | E2E onboarding validation | |
| **10.AG**| Offboarding deactivation | Cleared clearances transition employee status to Offboarded and is_active to False. | E2E offboarding validation | |
| **10.AH**| Exit Interview Privacy | Exit interview hidden from departing employee, visible to admin. | E2E exit interview validation | |
| **10.AI**| Performance Cycle Trigger | Scheduler triggers cycle, instances, and draft legacy performance records. | E2E performance validation | |
| **10.AJ**| Goals Cascade & Weight | Parent goal links with weight validations. | E2E performance validation | |
| **10.AK**| Feedback entries visibility | Subject cannot view ManagerOnly continuous feedback logs. | E2E performance validation | |
| **10.AL**| Performance finalization | Average ratings calculated and synced to legacy table status Completed. | E2E performance validation | |
| **10.AM**| Performance calibration | Calibration adjustments update instance and legacy rating. | E2E performance validation | |
| **10.AN**| PIP confidentiality | Subject/manager views PIP, peer receives 404. | E2E performance validation | |
| **10.AO**| Incident reporting | Reporter and manager view safety incidents, peer receives 403/404. | E2E health safety validation | |
| **10.AP**| Confidential medical cases | Employee and H&S Officer view cases, direct manager gets 404. | E2E health safety validation | |
| **10.AQ**| EAP Referral visibility | Employee views referral status, manager and peer get 404. | E2E health safety validation | |
| **10.AR**| Read-audit logger | Reading occupational health case or EAP referral creates audit log entry. | E2E health safety validation | |
| **10.AS**| Health safety isolation | Org 1 cannot see Health safety incident/cases of Org 2. | Cross-tenant queries | |
| **10.AT**| RTW Plan Stage progress | RTW plan schedule transitions stage, audit logs. | E2E health safety validation | |
| **10.AU**| RTW Check-in Aegra | Scheduler reminds H&S Officer generic text. | `/system/jobs/return_to_work_checkin_reminder_task/trigger` | |
| **10.AV**| Grievance anonymity preference | Employee files anonymous preference grievance, filer not exposed in ER case. | E2E employee relations validation | |
| **10.AW**| ER case & investigation | Employee files grievance, blocked from full case/notes. Officer has full view. | E2E employee relations validation | |
| **10.AX**| Disciplinary warnings | Employee reads warning, peer gets 404. Soft warning flagged on skip steps. | E2E employee relations validation | |
| **10.AY**| ER Read Audit | Reading ER cases or whistleblower reports triggers read audit logs. | E2E employee relations validation | |
| **10.AZ**| Whistleblower reports | whistleblower logs anonymous, Ethics Officer reads, peer gets 404. | E2E employee relations validation | |
| **10.BA**| Compliance deadline rollover | Recorded completion rolls next due date per Monthly/Annual recurrence. | E2E compliance validation | |
| **10.BB**| Compliance reminders | Aegra job alerts Admins of upcoming deadlines. | `/system/jobs/compliance_obligation_reminder_task/trigger` | |
| **10.BC**| Work Auth alerts | Near-expiry authorization triggers employee & Admin notifications. | `/system/jobs/work_authorization_expiry_check_task/trigger` | |
| **10.BD**| ER tenant isolation | Org 1 cannot see ER cases or compliance calendar of Org 2. | Cross-tenant REST queries | |
| **10.BE**| HR Analytics | Headcount, pay equity, and attrition risk scores computed accurately. | `GET /api/v1/analytics/dashboard` | |
| **10.BF**| Pulse Surveys Anonymity | Anonymous survey response saves `employee_id` as NULL in DB. | `POST /engagement/surveys/{id}/responses` | |
| **10.BG**| Peer Kudos Feed | Public kudos feed listable by any authenticated employee. | `POST/GET /engagement/kudos` | |
| **10.BH**| AI Safety Escalation | Restricted medical/ER query blocks access and auto-escalates helpdesk ticket. | `POST /api/v1/ai/query` | |
| **10.BI**| Contractor Conversion | Contingent worker converted to core Employee record, status moves to Converted. | `POST /contractors/workers/{id}/convert` | |
| **10.BJ**| Global Mobility & Visa | Visa expiry Aegra task alerts employee and Admin when close to expiry. | `/system/jobs/visa_expiry_check_task/trigger` | |
| **10.BK**| Fleet Management | Vehicles and maintenance records logged and tracked with cost inputs. | `POST/GET /fleet/vehicles` | |
| **10.BL**| Module 9 Tenant Isolation| Org 1 cannot see pulse surveys, kudos, helpdesk tickets, visas, or contractors of Org 2. | Cross-tenant REST queries | |
| **10.BM**| Statutory IDs Privacy | Statutory IDs stored encrypted. Filer/Ethics views decrypted, others get 403/404. | E2E python validation client | |
| **10.BN**| Maternity Leave Min | Maternity Leave under 182 days rejected by statutory leave policy check. | E2E leave validation client | |
| **10.BO**| India Statutory Payroll | Basic reclassification, EPF, ESI, PT, TDS, Bonus, Gratuity, LWF calculated per India rules. | E2E payroll calculation client | |
| **10.BP**| Statutory Registers | Wage, Attendance, and EPF Registers queryable and formatted correctly. | `GET /api/v1/compliance/registers/*` | |
| **10.BQ**| Gratuity Offboard Trigger | Offboarding completion triggers Gratuity payout-on-separation for tenure >= 5 years. | E2E offboarding validation | |
| **10.BR**| Filing Reminders Job | Aegra scheduler reminds Officers/Admins of Form 24Q, ECR, Form 16 deadlines. | `/system/jobs/statutory_filing_reminder_task/trigger` | |
| **10.BS**| POSH Complaint RLS | POSH complaint visible only to assigned committee members and Ethics/Compliance Officers. Direct manager gets 404. | E2E POSH validation client | |
| **10.BT**| POSH inquiry alarm | 90-day inquiry deadline alarm triggers successfully and alerts committee. | `/system/jobs/posh_inquiry_deadline_reminder_task/trigger` | |
| **10.BU**| CLRA Threshold check | CLRA engagement worker counts >= 20 trigger statutory CLRA applicability flag. | E2E CLRA validation client | |
| **10.BV**| DPDP Consent withdrawal| Consent record withdrawal updates `withdrawn_at` without deleting record. | E2E DPDP validation client | |
| **10.BW**| Job Architecture Link | ATS hire conversion maps work_location, legal_entity, job_grade, family to Employee. | `POST /recruiting/candidates/{id}/convert` | |
| **10.BX**| BGV Privacy | BGV check visible to subject employee and Recruiters/Admins. Peers receive 404. | E2E BGV validation client | |
| **10.BY**| BGV Stuck reminder | Stuck BGV checks reminder alerts Recruiters/Admins. | `/system/jobs/background_verification_pending_reminder_task/trigger` | |
| **10.BZ**| LOA Case Privacy / RLS| Manager sees dates and status, but medical details (loa_type, linked_rehab_case_id) are masked. Documentation is 404/denied. | E2E LOA privacy check | |
| **10.CA**| Maternity Statutory Min| Statutory-Protected LOA linked to Maternity leave must meet the 182-day minimum. | `POST /api/v1/loa/cases` | |
| **10.CB**| PIP Disciplinary link | Disciplinary action contains `pip_id` referencing a PIP, building a traceable chain. | `POST /api/v1/employee-relations/disciplinary-actions` | |
| **10.CC**| Pack-driven Obligations | Compliance obligations (PF/ESI/TDS/Form 16) populate automatically based on filing templates. | `GET /api/v1/compliance/obligations` | |
| **10.CD**| LOA Expiry reminder | Aegra job alerts Health & Safety Officers of LOA cases nearing expected end date. | `/system/jobs/loa_extension_reminder_task/trigger` | |

