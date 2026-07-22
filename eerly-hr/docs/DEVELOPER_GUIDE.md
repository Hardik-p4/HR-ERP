# Eerly HR — Developer Onboarding & Contribution Guide

Welcome to Eerly HR! This guide is written for software engineers joining the project. It assumes familiarity with Python 3.13, FastAPI, SQLAlchemy 2.0, and Docker, but requires no prior knowledge of this codebase's internal patterns.

---

## 1. Getting Started (Cold Start to Local API)

Follow these steps to boot the local environment, apply database migrations, and launch the development API server.

### Prerequisites Check
Before starting, ensure your system has `uv` and `docker` installed:
```bash
uv --version
docker --version
docker compose version
```

### Step 1: Environment Setup
Clone the repository and navigate into the `eerly-hr/` directory:
```bash
cd eerly-hr
```

Copy the environment template to `.env`:
```powershell
# Windows PowerShell
Copy-Item .env.example .env
```
```bash
# Linux / macOS
cp .env.example .env
```

Verify that `.env` contains the correct host-mapped ports:
- `DATABASE_URL=postgresql://eerly_user:eerly_password@localhost:5433/eerly_hr`
- `REDIS_HOST=localhost`
- `REDIS_PORT=6381`
- `QDRANT_URL=http://localhost:6334`

### Step 2: Install Dependencies via `uv`
Sync virtual environment dependencies using `uv`:
```bash
uv sync
```

### Step 3: Boot Infrastructure Stack via Docker
Start PostgreSQL, Redis, Qdrant, and the API container in detached mode:
```bash
docker compose up -d
```

Confirm container health:
```bash
docker ps
```
The stack assigns the following ports (verified in `docs/PORTS.md` and `docker-compose.yml`):
- **API Server**: Host port `8060` (container 8060 — *Port 8000 is intentionally avoided to prevent collisions*)
- **PostgreSQL**: Host port `5433` (container 5432)
- **Redis**: Host port `6381` (container 6379)
- **Qdrant**: Host port `6334` (container 6333)

### Step 4: Run Database Migrations
Apply all schema changes using Alembic:
```bash
uv run alembic upgrade head
```
Expected revision output: `b7e4f9a21c03 (head)` or latest revision.

### Step 5: Start Local API Server
Run the FastAPI development server with auto-reload:
```bash
uv run uvicorn app.api.main:app --host 0.0.0.0 --port 8060 --reload
```

Verify health endpoints:
```bash
curl http://localhost:8060/api/v1/health/liveness
curl http://localhost:8060/api/v1/health/readiness
```
Swagger UI is accessible at `http://localhost:8060/docs`.

---

## 2. Project Structure Walkthrough

All application source code resides in `app/`:

```text
app/
├── ai/                      # Aegra AI ReAct agent, Qdrant vector memory, & background scheduler
│   ├── agent.py             # ReAct intent parser, tool call router, & safety interceptor
│   ├── scheduler.py         # Aegra background job loop & lock acquisition logic
│   └── memory/              # Qdrant vector store memory helpers
├── api/                     # FastAPI presentation layer
│   ├── main.py              # Application factory, middleware registration, & router inclusions
│   └── v1/
│       ├── middleware/      # Correlation ID & telemetry middleware
│       └── routers/         # REST endpoint routers (core, payroll, recruiting, etc.)
├── config/                  # Pydantic settings loading (.env parser)
├── database/                # Database ORM, migrations, & repositories
│   ├── models/              # SQLAlchemy model definitions (BaseDBModel, Employee, etc.)
│   ├── repositories/        # BaseRepository implementations
│   └── session/             # Engine and SessionLocal initialization
├── domain/                  # Pure domain entities, value objects, & exception classes
│   ├── entities/            # Domain exceptions (PermissionDeniedException, EntitlementException)
│   └── value_objects/       # Immutable domain types
├── integrations/            # Third-party service connectors (S3, email, webhooks)
├── logging/                 # Structlog structured logging configuration
├── permissions/             # Plan entitlement configs (PLAN_FEATURES) & gating
├── security/                # Security enforcement subsystem
│   ├── audit/               # Append-only audit logging service (create_audit_entry)
│   ├── authentication/      # OAuth2 JWT token generation & verification
│   ├── context.py           # ContextVar storage & RLS (apply_employee_security_filter)
│   ├── encryption/          # Fernet 256-bit field-level encryption (sensitive.py)
│   ├── lock.py              # Redis distributed lock manager (acquire_lock)
│   └── rate_limit.py        # Redis sliding window rate limiter & brute force protection
├── services/                # Business logic, workflows, & write pipeline
│   ├── jurisdiction_resolver.py # Single source of truth for Compliance Pack rules
│   ├── pipeline.py          # 11-step transaction write pipeline (execute_write_pipeline)
│   └── stubs.py             # Domain service execution methods
├── telemetry/               # Prometheus metrics collection
├── utils/                   # Pagination & query filtering helpers
└── validation/              # Request schema validators
```

---

## 3. How to Add a New Entity or Functional Module

Adding a new feature or domain module follows a standardized 6-step pattern across the codebase.

### Worked Example: Adding a "Vehicle Incident" feature to Fleet Management

#### Step 1: Create the SQLAlchemy Model
In `app/database/models/analytics_engagement_extensions.py` (or a new model file):
```python
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.database.models.base import Base, BaseDBModel
from uuid import UUID

class HRVehicleIncident(Base, BaseDBModel):
    __tablename__ = "hr_vehicle_incidents"

    vehicle_id: Mapped[UUID] = mapped_column(ForeignKey("hr_fleet_vehicles.id"), nullable=False)
    driver_employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id"), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    damage_cost: Mapped[float] = mapped_column(nullable=False, default=0.0)
```
Add the new model export to `app/database/models/__init__.py`.

#### Step 2: Generate and Run Migration
```bash
uv run alembic revision --autogenerate -m "create vehicle incidents table"
uv run alembic upgrade head
```

#### Step 3: Define Permissions and Subscription Entitlements
1. Register permission string (e.g. `"fleet:incident_create"`) in `app/database/models/auth.py`.
2. Add entitlement key `"fleet"` to target plans in [`app/permissions/plan_config.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/permissions/plan_config.py):
```python
PLAN_FEATURES = {
    "Pro": [..., "fleet"],
    "Enterprise": [..., "fleet"]
}
```

#### Step 4: Implement Service Method via Write Pipeline
In `app/services/stubs.py` (or a dedicated service class):
```python
from app.services.pipeline import execute_write_pipeline

class FleetService:
    def report_incident(self, db, actor, data):
        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=lambda: self._validate_input(data),
            business_validation_fn=lambda: self._validate_business_rules(data),
            duplicate_detection_fn=lambda: None,
            permission_name="fleet:incident_create",
            entitlement_name="fleet",
            approval_validation_fn=None,
            repository_transaction_fn=lambda: self._save_incident(db, actor, data),
            audit_action="FLEET_INCIDENT_REPORTED",
            audit_entity_name="HRVehicleIncident",
            domain_event_fn=lambda result: None,
            notification_title="Vehicle Incident Reported",
            notification_message_fn=lambda r: f"Incident reported for vehicle {r.vehicle_id}",
            notification_employee_id_fn=lambda r: r.driver_employee_id
        )
```

#### Step 5: Add Security Filter to Context RLS
In [`app/security/context.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/security/context.py) inside `apply_employee_security_filter`:
```python
if model_class == HRVehicleIncident:
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    if is_admin:
        return query
    return query.filter(HRVehicleIncident.driver_employee_id == current_user.id)
```

#### Step 6: Expose API Router & Register in `main.py`
Create router in `app/api/v1/routers/fleet.py`:
```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.v1.dependencies.db import get_db
from app.api.v1.dependencies.auth import get_current_user

router = APIRouter(prefix="/fleet", tags=["Fleet"])

@router.post("/incidents")
def report_incident(data: IncidentSchema, db: Session = Depends(get_db), current_user = Depends(get_current_user)):
    return fleet_service.report_incident(db, current_user, data)
```
Include router in `app/api/main.py`:
```python
app.include_router(fleet_router, prefix="/api/v1")
```

---

## 4. Testing Conventions

### Running Tests
Execute the pytest suite using `uv`:
```bash
# Run full test suite
uv run pytest

# Run specific test file
uv run pytest tests/integration/test_compliance_pack.py

# Run with verbose output
uv run pytest -v
```

### Database Isolation Fixture (`tests/conftest.py`)
All unit and integration tests automatically run inside a non-committing transaction wrapper (`db_transaction`).
- Every test receives a clean database savepoint.
- `db.commit()` calls executed inside service stubs commit to a nested SAVEPOINT rather than Postgres DDL.
- Upon test completion, `db_transaction` automatically rolls back all changes, preventing test pollution.

### Writing a Tenant Isolation Test
Follow this pattern when adding tests to verify cross-tenant data protection:

```python
import pytest
from app.domain.entities.exceptions import EntityNotFoundException, PermissionDeniedException

def test_tenant_isolation_prevents_cross_org_access(db_session, org_a_user, org_b_document):
    """Verify that a user from Organization A receiving a request for an ID from
    Organization B receives HTTP 404 / EntityNotFoundException rather than leaked data.
    """
    from app.services.stubs import document_service
    
    with pytest.raises(EntityNotFoundException):
        document_service.get_by_id(
            db=db_session,
            actor=org_a_user,
            document_id=org_b_document.id
        )
```

---

## 5. Key Conventions Checklist

Always adhere to these non-negotiable architectural rules:

- [ ] **11-Step Write Pipeline**: All state writes **must** use `execute_write_pipeline()` in `app/services/pipeline.py`. Never call `db.commit()` directly inside routers.
- [ ] **Tenant Scoping**: All database models **must** inherit from `BaseDBModel` (`app/database/models/base.py`) to include `organization_id`, `version`, and `is_deleted`.
- [ ] **404 Not 200 Null on Denied Access**: When a user queries a resource that belongs to another organization or a record they lack permission to view, return `404 Not Found` (`EntityNotFoundException`) or empty list `[]`. **Never return 200 OK with `null` fields.**
- [ ] **System Actor Job Auditing**: System-initiated background jobs must set `actor_type="system"` and `actor_id=NULL` (or use `ZERO_ACTOR_ID` Sentinel in context) when logging to `audit_logs` to prevent FK constraint violations.
- [ ] **No Placeholders or Mock Stubs**: Every service method, endpoint, and calculation must be fully implemented with real logic. Dummy placeholder responses are forbidden.
- [ ] **Optimistic Locking**: Always call `.touch(updated_by=actor.id)` when modifying records to increment the `version` counter.

---

## 6. Common Pitfalls & Historical Bugs Fixed

### 1. Audit Log `actor_id` Foreign Key Violation on System Background Jobs
- **The Issue**: Background jobs (e.g. attendance reconciliation, leave accruals) run automatically without an authenticated user context. Early builds attempted to insert `actor_id = ZERO_ACTOR_ID` (`00000000-0000-0000-0000-000000000000`) into `audit_logs`, triggering PostgreSQL Foreign Key constraint errors because no employee exists with ID `00000000-0000-0000-0000-000000000000`.
- **The Fix**: Migration `b7e4f9a21c03` added `actor_type` (`"user"` vs `"system"`) and made `actor_id` nullable. `create_audit_entry` automatically converts `ZERO_ACTOR_ID` to `actor_id = None` and sets `actor_type = "system"`.

### 2. 200 OK + Null Information Leak Security Flaw
- **The Issue**: Endpoint handlers previously returned `200 OK` with `{"data": null}` when an employee requested a document or payslip ID belonging to another user. This leaked the existence of valid IDs to unauthorized actors.
- **The Fix**: `apply_employee_security_filter` filters out non-accessible records at the SQL level, causing queries to return no results and throwing `EntityNotFoundException` (HTTP 404).

### 3. SQLite Fallback on Missing `.env`
- **The Issue**: Running `alembic` commands without an active `.env` file fell back to an in-memory SQLite database, masking PostgreSQL-specific JSONB and UUID column migration bugs.
- **The Fix**: Environment initialization enforces Postgres connection checks. Always ensure `.env` is created from `.env.example` before running migrations.
