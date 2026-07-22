# Eerly HR — Standalone Enterprise ERP

Eerly HR is a fully independent, separately deployable Human Resource and Payroll ERP engine. It is designed to run completely standalone and integrates with external applications (like Eerly Studio) purely over REST APIs.

---

## 1. Technology Stack

| Layer | Technology |
|---|---|
| **Language** | Python 3.13 |
| **Framework** | FastAPI |
| **ORM** | SQLAlchemy 2.x |
| **Migrations** | Alembic |
| **Database** | PostgreSQL 15 |
| **Cache / Locks** | Redis (rate-limiting, session cache, distributed job locks) |
| **AI / Scheduling** | Aegra — in-process ReAct agent + background job scheduler |
| **Vector Store** | Qdrant (semantic memory for Aegra AI layer) |
| **Observability** | Structlog + Prometheus metrics + OpenTelemetry |

> **Note:** Celery has been removed. All background/scheduled jobs are driven by the built-in
> **Aegra Background Scheduler** that starts automatically alongside the FastAPI server.

---

## 2. Core Modules

Eerly HR is built with a modular, isolated architecture spanning 14 functional areas:

1. **Document Management:** Versioned employee vaults, confidentiality tiers, policy acknowledgments, and access audit logs.
2. **Travel & Expense Management:** Travel pre-approvals, multi-currency claims, automatic policy flag generation (over limit, missing receipts, duplicate checks), and corporate card matching.
3. **Payroll Engine:** Salary structure versioning, statutory deductions (India single-country rules: PF, ESI, TDS), garnishments, compensation revisions, and reprocess policies.
4. **Recruiting / Applicant Tracking System (ATS):** Requisition approvals, pipeline tracking, interviewer scorecard isolation, candidate referrals, and auto-conversion to employee records.
5. **Onboarding & Offboarding:** Standard checklist templates, buddy/mentor tracking, exit interviews, and automated status/account toggles.
6. **Goals & Performance Review:** Time-bounded cycles, OKRs with weight cascading, feedback visibility tiers (Public, Manager Only), peer review questionnaire collection, calibration adjustments, and PIP tracking.
7. **Health, Safety & Rehabilitation:** Safety incidents with witness attachments, occupational medical cases, EAP counseling status, rehabilitation tracking, and return-to-work plans under need-to-know access boundaries.
8. **Employee Relations & Compliance Calendar:** Grievance intake (with whistleblower privacy preferences), ER investigation cases/notes, disciplinary escalation warnings, jurisdiction-aware compliance obligations calendar, and EEO/privacy requests.
9. **HR Analytics, Engagement & Extensions:** Headcount/tenure dashboard analytics, explainable attrition risk scoring, pulse surveys, peer kudos feeds, AI Helpdesk, global mobility (visas), contingent workforce, and fleet vehicles tracking.
10. **Position Management & Compensation Planning:** Budgeted position slots (`HRPosition`), position occupancy history, merit review cycles (`HRCompCycle`), budget pool allocations (`HRCompBudgetPool`), and manager merit recommendations (`HRMeritRecommendation`).
11. **Succession Planning:** Critical position identification, successor pools (`HRSuccessionPool`), 9-box talent grid placement, development plan linkages, and bench strength risk reporting.
12. **People Analytics & DEI Reporting:** Aggregate workforce dashboards (headcount budgeted vs actual, turnover, succession risk rollups, aggregate compensation distributions, compliance status), and DEI governance shell.
13. **LMS Depth & Certifications:** Structured course catalog (`HRCourse`) with mandatory compliance tracking, content references, skills auto-updating, and employee certifications (`HRCertification`, `HREmployeeCertification`) with automated expiry alerts.
14. **Open Enrollment & Benefits Workflow:** Plan year and open enrollment windows (`HRBenefitPlan`), qualifying life event reporting (`HRBenefitLifeEvent`) opening 30-day special enrollment windows, and window validation engine.

---

## 3. Service Ports

| Service | Host Port | Notes |
|---|---|---|
| **Eerly HR API** | `8060` | `http://localhost:8060` — FastAPI REST + Swagger |
| **PostgreSQL** | `5433` | Host port 5433 avoids clash with a native Windows pg on 5432 |
| **Redis** | `6379` | Cache, rate-limiting, distributed scheduler locks |
| **Qdrant** | `6334` | Vector store for Aegra AI memory |

See [`docs/PORTS.md`](docs/PORTS.md) for the full endpoint reference.

---

## 4. Directory Layout

```text
eerly-hr/
├── app/
│   ├── ai/                    # Aegra agent, ReAct tools, Qdrant memory, scheduler
│   ├── api/v1/                # Versioned REST router controllers
│   ├── config/                # Environment configuration settings
│   ├── database/              # SQLAlchemy session and model definitions
│   ├── domain/                # Pure business logic entities and exceptions
│   ├── integrations/          # Plugin adapter surface (Studio integration)
│   ├── logging/               # Structlog initialization
│   ├── permissions/           # Subscription feature and capacity gates
│   ├── repositories/          # Core repository interfaces
│   ├── security/              # JWT auth, RBAC, encryption, rate-limit, locks
│   ├── services/              # CQRS commands and background workflows
│   ├── telemetry/             # Request-tracking and Prometheus middleware
│   └── utils/                 # Pagination and formatting helpers
├── database/                  # Alembic DB migrations
├── deployment/                # Kubernetes deploy manifests
├── desktop/                   # Standalone HTML API console tool
├── docker/                    # Dockerfiles
├── docs/                      # Architecture docs, ER diagrams, integration contract
├── tests/                     # Pytest test suites
└── pyproject.toml             # uv / PEP 517 dependency spec
```

---

## 5. Quick Start (Development)

### A. Environment Setup
```bash
# Navigate to workspace
cd eerly-hr

# Install dependencies into an auto-managed virtualenv
uv sync
```

### B. Configure Environment
```bash
# Copy the example and fill in real values
cp .env.example .env
```

Key variables:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | — | `postgresql+psycopg2://...` |
| `SECRET_KEY` | — | JWT signing secret |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `QDRANT_URL` | `http://localhost:6334` | Qdrant vector store |

### C. Run Unit Tests
```bash
uv run pytest
```

### D. Run Full Stack (Docker Compose)
```bash
docker-compose up --build
```

The FastAPI docs will be available at **`http://localhost:8060/docs`**.

---

## 6. Aegra AI + Background Scheduler

The **Aegra** framework provides two capabilities that previously required separate services:

### 6.1 ReAct Agent (`POST /api/v1/ai/query`)
A built-in ReAct (Reason + Act) agent that accepts natural language HR queries. It selects from a registered set of HR tools (headcount lookup, leave balance query, policy retrieval, etc.), invokes them against the live database, and composes a final answer. Conversation context is stored in Qdrant per-user, per-tenant.

```bash
curl -X POST http://localhost:8060/api/v1/ai/query \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"query": "How many employees are on leave this week?"}'
```

### 6.2 Background Scheduler
All background jobs run in-process on a daemon thread. The scheduler polls job intervals every 10 seconds and uses **Redis distributed locks** (`acquire_lock`) to guarantee each job fires at most once across multiple running API instances.

| Job Name | Interval | Description |
|---|---|---|
| `reconcile_attendance` | Daily | Flag missing check-outs, anomalies |
| `accrue_leave_balances` | Monthly | Periodic balance accrual per policy |
| `send_leave_reminders` | Daily | Nudge pending leave/approval holders |
| `check_asset_expiries` | Daily | Flag overdue asset returns |
| `trigger_performance_cycle` | Quarterly | Start review cycles |
| `return_to_work_checkin_reminder_task` | Daily | Nudge check-ins for active return-to-work plans |
| `compliance_obligation_reminder_task` | Daily | Alert admins of upcoming deadlines (<= 7 days) |
| `work_authorization_expiry_check_task` | Daily | Alert employee and admins of auth expiry (<= 30 days) |
| `visa_expiry_check_task` | Daily | Alert employee and admins of visa expiry (<= 30 days) |
| `contract_expiry_check_task` | Daily | Alert admins of contractor contract expiry (<= 14 days) |
| `benefits_enrollment_window_reminder_task` | Daily | Alert employees of benefits open enrollment closing (<= 5 days) |

**Manual trigger** (admin only):
```bash
curl -X POST http://localhost:8060/api/v1/system/jobs/reconcile_attendance/trigger \
  -H "Authorization: Bearer <token>"
```

---

## 7. API Console Tool

The project includes a lightweight, client-side testing interface at [`desktop/eerly_hr.html`](desktop/eerly_hr.html). Open it directly in any browser — no build step required.

### How to Use

1. **Start the API locally:** via Docker Compose or `uv run uvicorn app.api.main:app --port 8060`.
2. **Open the file in a browser:** Double-click `desktop/eerly_hr.html`.
3. **Set the base URL:** Default is `http://127.0.0.1:8060/api/v1`.
4. **Log in & Test:** Enter credentials to fetch a token and test CRUD on Employees, Departments, and Leaves.

> [!NOTE]
> Open this tool in two separate browser tabs and log in as different organization administrators
> (e.g. Org A and Org B) to manually verify tenant isolation: confirm that resources from one
> tenant are never visible to the other.

---

## 8. Documentation

| File | Contents |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System architecture and layer descriptions |
| [`docs/INTEGRATION.md`](docs/INTEGRATION.md) | Studio adapter contract; Qdrant notes; Atlassian placeholder |
| [`docs/PORTS.md`](docs/PORTS.md) | Full port map, endpoint reference, deprecated services |
| [`docs/ER_DIAGRAM.md`](docs/ER_DIAGRAM.md) | Entity-relationship overview |
