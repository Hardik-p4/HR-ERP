# Eerly HR — Studio Integration Specification

Eerly HR is a fully independent, separately deployable ERP system. Integration with Eerly Studio (or any external system) is conducted exclusively through REST APIs secured by API Keys. 

> [!IMPORTANT]
> **Boundary Integrity:** No shared databases, no shared migrations, and no direct ORM model imports are permitted across system boundaries.

---

## 1. Authentication Contract
All integration requests must present the API Key using the `X-API-Key` HTTP Header:

```http
GET /api/v1/health/liveness HTTP/1.1
Host: hr.eerly.local
X-API-Key: secure-secret-key-here
Content-Type: application/json
```

---

## 2. API Schema Payloads

### A. Create Employee
* **Endpoint:** `POST /api/v1/auth/employees`
* **Request Payload:**
```json
{
  "email": "developer@eerly.studio",
  "password_hash": "$2b$12$...",
  "first_name": "Studio",
  "last_name": "Developer",
  "department_id": "8fa8b2b1-591a-471e-a4b5-555e61234567"
}
```

### B. Mark Attendance
* **Endpoint:** `POST /api/v1/hr/attendance`
* **Request Payload:**
```json
{
  "employee_id": "c30e5f2a-e1cf-4d92-bb8a-21cb81f44222",
  "date": "2026-07-15",
  "clock_in": "2026-07-15T09:00:00Z"
}
```

### C. Request Leave
* **Endpoint:** `POST /api/v1/hr/leaves`
* **Request Payload:**
```json
{
  "employee_id": "c30e5f2a-e1cf-4d92-bb8a-21cb81f44222",
  "leave_type": "Sick",
  "start_date": "2026-07-20",
  "end_date": "2026-07-22"
}
```

---

## 3. Client Adapter Usage (`studio_adapter.py`)
To integrate Eerly Studio, instantiate and use the zero-dependency adapter:

```python
from app.integrations.plugin.adapters.studio_adapter import EerlyHRPluginAdapter

# Initialize Adapter
hr_client = EerlyHRPluginAdapter(
    base_url="http://hr-service:8000",
    api_key="your-secure-m2m-api-key"
)

# Call API Methods
response = hr_client.mark_attendance(
    employee_id="c30e5f2a-e1cf-4d92-bb8a-21cb81f44222",
    clock_data={
        "date": "2026-07-15",
        "clock_in": "2026-07-15T09:00:00"
    }
)
print(response)
```

---

## 4. Qdrant Vector Memory (AI Layer)

The Aegra AI layer uses a Qdrant collection (`conversation_memory`) to store and retrieve semantic context across HR queries. The Qdrant instance is separate from PostgreSQL and stores no personally identifiable records — it stores query text and session metadata only.

All Qdrant searches are scoped to the requesting tenant's `organization_id`, preserving the same tenant isolation guarantees as the REST API layer.

Connection is configured via `QDRANT_URL` in `.env`. Default host port mapping: `6334:6333`.

---

## 5. Atlassian Integration (Reserved)

> **Atlassian integration: role not yet decided, reserved for future work.**
>
> No Jira, Confluence, or Atlassian API code, configuration, or dependencies are present in this release. This section is a placeholder to ensure the integration surface is tracked. When the integration role is defined, implement it here as a new REST adapter under `app/integrations/plugin/adapters/atlassian_adapter.py`, following the same API-key boundary pattern used for the Studio adapter.
