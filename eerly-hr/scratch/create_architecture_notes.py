import os

vault_dir = r"c:\Users\Dell\Desktop\ERP\obsidian_vault\Architecture"
os.makedirs(vault_dir, exist_ok=True)

notes = {}

# 1. System Architecture.md
notes["System Architecture.md"] = """---
title: System Architecture
aliases: [System Design, Hexagonal Blueprint]
tags: [architecture, overview, system-design]
status: implemented
created: 2026-07-19
updated: 2026-07-19
---

# Overview
Eerly HR is a fully independent, separately deployable Human Resource and Payroll ERP engine built using Python 3.13 and FastAPI. It operates in a tenant-isolated, modular model, exposing REST APIs to clients (like Eerly Studio) and running scheduled background processes locally. The system is designed to run in containerized environments (Docker, Kubernetes) and depends on PostgreSQL for transactional data, Redis for caching, rate-limiting, and locks, and Qdrant for semantic AI memory.

# Purpose
This document provides a high-level view of the entire Eerly HR ERP deployment and runtime architecture. It defines the logical tiers, external integrations, storage engines, and internal task workers.

# Problem it Solves
- **Coupling of Services:** Avoids database-level coupling between different business units or client applications by exposing clean REST APIs.
- **Background Scaling:** Eliminates the overhead of complex, separate broker stacks (like RabbitMQ + Celery) in favour of an in-process, lightweight distributed scheduler (Aegra) utilizing Redis.
- **Tenant Leakage:** Restricts database queries and semantic AI interactions to the tenant's organizational boundaries dynamically.

# How it Works
1. **API Requests:** Clients send authenticated REST requests to the FastAPI application (listening on port 8060).
2. **Persistence Layer:** Structured relational entities are written to a PostgreSQL database (mapped to host port 5433).
3. **Caching and Lock manager:** The API instances talk to a shared Redis cache (port 6379) to check rate-limits, store sessions, and acquire distributed mutex locks to ensure background job idempotency.
4. **AI Semantic Store:** Natural language inquiries are queried against a Qdrant vector database (port 6334) to retrieve user/tenant context from the `conversation_memory` collection.
5. **Background Workflows:** Instead of spawning separate worker processes, an in-process Aegra scheduler thread runs continuously, checking interval-based jobs every 10 seconds and spawning lightweight threads to execute them.

# Internal Architecture
- **API Entrypoint:** [[API Layer]] in `app/api/main.py`
- **Database Access:** [[Database Design]] session in `app/database/session/session.py`
- **Background Scheduler:** [[Scheduler]] in `app/ai/scheduler.py`
- **AI Vector Integration:** [[RAG]] in `app/ai/memory/qdrant_memory.py`

# Workflow
1. Request received at Nginx/Ingress.
2. Routed to Uvicorn running FastAPI.
3. Middleware pipeline applies correlation IDs, Prometheus metrics, and CORS policies.
4. Router invokes dependency validation (API key, user authentication, or RBAC check).
5. Service command or query executes within a database transaction.
6. Event handlers notify external endpoints or insert notifications.
7. Aegra daemon triggers asynchronous reminders/maintenance checks based on active Redis locks.

# Mermaid Diagram
```mermaid
graph TD
    Client[Eerly Studio Client / HTML Console] -->|HTTPS REST / Port 8060| API[FastAPI Web Server / Uvicorn]
    subgraph Eerly HR ERP Stack
        API -->|ORM SQLAlchemy| DB[(PostgreSQL 15 / Port 5433)]
        API -->|Cache / Rate-limiting / Locks| Redis[(Redis / Port 6379)]
        API -->|Embedding Retrieval| Qdrant[(Qdrant Vector DB / Port 6334)]
        API -->|Spawns Thread| Aegra[Aegra Background Scheduler]
        Aegra -->|Acquires lock| Redis
        Aegra -->|Reads/Updates| DB
    end
```

# Code Walkthrough
- `app/api/main.py`: Registers routes, CORS headers, telemetry pipelines, and exceptions. Handles Uvicorn lifespan where `scheduler_loop()` is spawned.
- `app/ai/scheduler.py`: Contains the `scheduler_loop()` daemon thread, checking job timers against Redis metadata stamps.
- `docker-compose.yml`: Maps ports for PostgreSQL (5433), Redis (6379), Qdrant (6334), and API (8060).

# Best Practices
- **Separate Port Mapping:** Always map internal container port 5432 to host port 5433 in local development to avoid collision with pre-existing local PostgreSQL engines.
- **In-Process Scheduler Run:** Ensure background jobs do not block the main asyncio event loop by using `asyncio.to_thread` during job trigger execution.

# Common Mistakes
- **Assuming Celery is running:** Running the stack expecting Celery queues to be active will fail since all scheduler tasks run inside the FastAPI process.
- **Tenancy Bypass:** Accessing SQL queries directly without passing them through `apply_employee_security_filter()` bypasses tenant isolation.

# Performance Notes
- **Lightweight Threads:** Background jobs use Python's native threading pool to avoid consuming asynchronous event-loop threads.
- **Sorted Set Limiting:** IP rate limiting operates as a sliding window in Redis to prevent memory bloating.

# Security Notes
- **Multi-Tenancy:** The database schema is unified, but logically isolated via `organization_id` filters applied dynamically at the query-generation layer.
- **REST boundaries:** External services never touch PostgreSQL directly, preventing structural dependency coupling.

# ERP Example
In SAP S/4HANA, the system architecture utilizes an application server (NetWeaver) speaking RFC or REST OData services, communicating with an in-memory database (HANA) and relying on the SAP Gateway for security and isolation, similar to the REST API / PostgreSQL decoupling here.

# Related Notes
- [[Clean Architecture]]
- [[API Layer]]
- [[Database Design]]
- [[Authentication]]

# Tags
#architecture #system-design #infrastructure #fastapi
\"\"\"

# 2. Clean Architecture.md
notes["Clean Architecture.md"] = """---
title: Clean Architecture
aliases: [Hexagonal Architecture, Onion Architecture]
tags: [architecture, clean-code, design-patterns]
status: implemented
created: 2026-07-19
updated: 2026-07-19
---

# Overview
Eerly HR follows Clean Architecture guidelines (also known as Hexagonal Architecture or Ports & Adapters). The codebase is split into concentric rings of responsibility where dependencies flow strictly inwards. The core business rules (Domain) reside at the center and have zero knowledge of external mechanisms like REST APIs, database technologies, or specific ORMs.

# Purpose
Ensures that business rules are highly testable, independent of databases, web frameworks, and external clients. It permits easy swapping of technologies (e.g., swapping a repository implementation or changing database dialects) without modifying core domain entities.

# Problem it Solves
- **Framework Coupling:** Keeps FastAPI specific abstractions (e.g., routers, request parameters) out of business decisions.
- **Database Dependency:** Allows domain logic to be written and tested without mocking database connections.
- **Test Fragility:** Facilitates fast unit testing of pure functions and domain exceptions.

# How it Works
1. **Domain Layer:** Contains raw structures and business exceptions. It has no dependencies.
2. **Repository Layer:** Declares abstract interfaces for reading and writing domain data.
3. **Service Layer (Orchestration):** Implements transaction boundaries and commands. Translates raw variables into entities, calls repository interfaces, enforces constraints, and dispatches outcomes.
4. **API Layer (Controller):** Handles HTTP parameters, payload validations (Pydantic), and status code responses. Maps FastAPI routes to Service layer operations.
5. **Infrastructure/Database Layer:** Implements concrete database-specific repositories (using SQLAlchemy) and configures connection pools.

# Internal Architecture
- **Domain Layer:** `app/domain/`
- **Service Layer:** `app/services/`
- **Repository Interface:** `app/repositories/`
- **Database Implementation:** `app/database/repositories/`
- **Presentation/API:** `app/api/v1/routers/`

# Workflow
```
[HTTP Request] ──> API Router ──> Service (Command/Query) ──> Repository Interface (Abstract)
                                                                    ▲
                                                                    │ (Dependency Injection)
                                                                    │
                                                              Concrete Database Repository
                                                              (SQLAlchemy, base models)
```

# Mermaid Diagram
```mermaid
graph TD
    API[API Layer / app.api.v1.routers] -->|Uses| Service[Service Layer / app.services]
    Service -->|Uses| RepInterface[Repository Interface / app.repositories]
    DatabaseRepo[Database Implementation / app.database.repositories] -->|Implements| RepInterface
    Service -->|Coordinates| Domain[Domain Entities / app.domain]
    DatabaseRepo -->|Maps to| SQLModels[SQLAlchemy Models / app.database.models]
```

# Code Walkthrough
- `app/domain/entities/exceptions.py`: Core domain exception classes.
- `app/repositories/`: Abstract repositories defining search, save, delete interfaces.
- `app/database/repositories/`: Implements those abstract methods utilizing SQLAlchemy sessions.
- `app/services/stubs.py`: Orchestrates business workflows by retrieving and saving models.

# Best Practices
- **No ORM in Domain:** Never import SQLAlchemy or import `app/database/models` inside `app/domain`.
- **Pure Entities:** Domain logic should only raise exceptions from `app/domain/entities/exceptions.py`.

# Common Mistakes
- **FastAPI Depends in Service:** Do not import or inject FastAPI's `Depends` or `HTTPException` inside services or repositories.
- **Direct DB Queries in Routers:** Routers must never execute SQLAlchemy queries directly; they must always route requests through services.

# Performance Notes
- **Lazy Initialization:** Repository instances are instantiated on-demand per-request via FastAPI dependency injection.

# Security Notes
- **Strict Decoupling:** Client authentication context is kept separate from database schemas, handled strictly at the API layer and the `context.py` security filter.

# ERP Example
In Odoo ERP, modules are written using a modular structure with models (ORM), views (XML), and controllers. However, Odoo couples business logic directly with its active record ORM class structures, unlike the decoupled repository/domain separation seen here.

# Related Notes
- [[System Architecture]]
- [[Folder Structure]]
- [[Dependency Flow]]
- [[Repository Pattern]]

# Tags
#architecture #clean-code #hexagonal-architecture #design-patterns
\"\"\"

# 3. Project Structure.md
notes["Project Structure.md"] = """---
title: Project Structure
aliases: [Modular Design, ERP Modularization]
tags: [architecture, codebase-organization]
status: implemented
created: 2026-07-19
updated: 2026-07-19
---

# Overview
The Eerly HR project is structured as a monolithic application containing highly isolated, decoupled subsystems (Modules). The modules share core capabilities (such as identity management, tenancy, audit logging, and scheduling) but maintain strict boundaries to support separation of concerns.

# Purpose
To outline the high-level grouping of packages within the codebase and define how business domains are isolated from infrastructural plumbing.

# Problem it Solves
- **Monolithic Spaghetti:** Prevents cross-module domain bleeding by dividing features into logical namespaces.
- **Inconsistent Configurations:** Unifies telemetry, database access, security protocols, and background schedules across all active modules.

# How it Works
The codebase divides its core assets into several primary components:
1. **Core Business Modules:** The functional logic is partitioned into 9 areas (Document Management, Travel/Expense, Payroll, recruiting/ATS, Onboarding/Offboarding, Goals/Performance, Health/Safety, ER & Compliance, Analytics/Engagement).
2. **Infrastructure Tiers:** Configurations, migrations, docker builds, and K8s deployment structures reside outside the main `app/` python folder.
3. **Cross-Cutting Concerns:** Shared services like auth validation, telemetry, rate-limiting, and auditable logging span all application files.

# Internal Architecture
- **Application Engine:** Located in `/app/`
- **Asset/Frontend Console:** Located in `/desktop/`
- **Infrastructure Configurations:** Located in `/docker/`, `/deployment/`, `/database/` (migrations)

# Workflow
When a new domain module is added to the system:
1. Model files are created in `app/database/models/` and registered in `app/database/models/__init__.py`.
2. Database migration is generated via `alembic revision --autogenerate`.
3. Repository interfaces and implementations are written to support query actions.
4. Business logic is placed in `app/services/stubs.py` or separate command files.
5. Router endpoints are created in `app/api/v1/routers/` and registered in `app/api/main.py`.

# Mermaid Diagram
```mermaid
graph TD
    Root[eerly-hr root]
    Root --> App[app/ - Core Application Engine]
    Root --> Mig[database/ - Alembic Migrations]
    Root --> Dep[deployment/ - K8s Manifests]
    Root --> Dsk[desktop/ - Standalone HTML Console]
    Root --> Dkr[docker/ - Dockerfiles]
    Root --> Tst[tests/ - Pytest Suites]
    
    App --> AI[ai/ - Aegra Agent & Scheduler]
    App --> API[api/ - Routers & Middleware]
    App --> DB[database/ - Session & SQL Models]
    App --> Sec[security/ - JWT, RBAC, Filters]
    App --> Svc[services/ - Business Workflows]
```

# Code Walkthrough
- `pyproject.toml`: Manages Python packages using the modern `uv` dependency manager.
- `alembic.ini`: Configures environment-aware connection targets for migration tracking.
- `desktop/eerly_hr.html`: Pure HTML client utility acting as a diagnostic REST console.

# Best Practices
- **No Shared Secrets:** Never check in credential values to `pyproject.toml` or docker files.
- **Single Migration Path:** Apply migrations sequentially to avoid database head divergency.

# Common Mistakes
- **Orphaned Routers:** Adding a router under `app/api/v1/routers/` without importing and including it in `app/api/main.py` makes the route unreachable.
- **Circular Imports:** Importing models across modules without utilizing lazy loading or structural decomposition causes circular import crashes at boot.

# Performance Notes
- **Venv Optimization:** Utilizing `uv` permits rapid, optimized package compiling and virtual environment synchronization.

# Security Notes
- **Desktop Isolation:** The HTML console operates strictly on client-side JS, containing zero server components to minimize attack surfaces.

# ERP Example
In Microsoft Dynamics 365, modules are grouped as independent application packages (Finance, Supply Chain, Commerce). They are deployed inside a shared environment but compile into distinct binaries, mimicking the module namespaces in Eerly HR.

# Related Notes
- [[Folder Structure]]
- [[System Architecture]]
- [[Clean Architecture]]

# Tags
#architecture #modularization #project-design
\"\"\"

# 4. Folder Structure.md
notes["Folder Structure.md"] = """---
title: Folder Structure
aliases: [Directory Layout, Codebase Tree]
tags: [architecture, documentation, directory]
status: implemented
created: 2026-07-19
updated: 2026-07-19
---

# Overview
This note documents the physical folder hierarchy of the Eerly HR project, mapping code folders to architectural responsibilities.

# Purpose
To serve as an onboarding map for developers, defining where source code, configuration scripts, testing assets, and deployment definitions are located.

# Problem it Solves
- **Misplaced Files:** Prevents developers from placing infrastructure scripts in core domain packages or writing tests in runtime directories.
- **Traceability:** Simplifies locating files when upgrading package versions or diagnosing build pipeline issues.

# How it Works
The codebase utilizes a modern Python project directory structure:
- **`app/`**: Holds all runtime modules. It is the application core.
- **`database/`**: Alembic configurations, migrations, and seed scripts.
- **`deployment/`**: Manifest files for container orchestrators (Kubernetes).
- **`desktop/`**: Client console tester.
- **`docker/`**: Custom runtime Docker files.
- **`docs/`**: Textual specifications, ER charts, and verification sheets.
- **`tests/`**: Automated integration and unit test scripts.

# Internal Architecture
Refer to the detailed layout below.

# Workflow
Not applicable (Structural Reference).

# Code Walkthrough
The main folder layout is as follows:
```text
eerly-hr/
├── app/
│   ├── ai/                    # Aegra ReAct Agent, Memory & Job Scheduler
│   ├── api/                   # API Routers, Middleware, Exceptions
│   ├── config/                # Environment Settings (Pydantic-Settings)
│   ├── database/              # SQLAlchemy session setup & Database Models
│   ├── domain/                # Pure business logic exceptions & domain entities
│   ├── integrations/          # External Adapter endpoints (Studio Adapter)
│   ├── logging/               # Structlog structured logger configurations
│   ├── permissions/           # Subscription feature limits & capability checks
│   ├── repositories/          # Core abstract repository interface declarations
│   ├── security/              # JWT tokens, RBAC, context filters & encryption
│   ├── services/              # Workflow commands, queries & workflow stubs
│   ├── telemetry/             # Request tracking middleware & Prometheus endpoint
│   ├── utils/                 # General helpers (Pagination, formatting)
│   └── validation/            # Schema validation constraints
├── database/                  # Alembic migration scripts and historical versions
├── deployment/                # K8s deploy manifests (Deployments, ConfigMaps)
├── desktop/                   # Standalone HTML diagnostic REST client
├── docker/                    # Dockerfile configurations
├── docs/                      # Technical specifications & port maps
└── tests/                     # Automated pytest testing suite
```

# Best Practices
- **Strict Adherence:** Always place files according to their designated package mapping (e.g. database schema migrations *only* go into `database/migrations/versions`).
- **No Cache Commits:** Ensure local caches (`.pytest_cache`, `.venv`, `.mypy_cache`) are included in `.gitignore`.

# Common Mistakes
- **Placing seeds in app:** Storing SQL database seed scripts inside `app/` packages instead of `database/seed/`.
- **Model import leaks:** Importing files from `app/api/v1/routers/` into `app/services/` violates layer boundaries.

# Performance Notes
- **Bytecode Exclusion:** Python is configured via `PYTHONDONTWRITEBYTECODE=1` in containers to keep the runtime directory clean of temporary `.pyc` files.

# Security Notes
- **Gitignore Integrity:** Ensure `.env` is listed in `.gitignore` to prevent sensitive credentials from leaking to source repositories.

# ERP Example
In Odoo ERP, the standard folder layout contains `addons/` where each directory is a standalone app module (e.g., `hr`, `hr_payroll`, `hr_expense`), grouping models, controllers, and views together. Eerly HR separates layers cleanly (Models, Routers, Services) across unified packages for better layer separation.

# Related Notes
- [[Project Structure]]
- [[Clean Architecture]]
- [[Dependency Flow]]

# Tags
#architecture #directory-layout #documentation
\"\"\"

# 5. Dependency Flow.md
notes["Dependency Flow.md"] = """---
title: Dependency Flow
aliases: [Dependency Inversion, Package Coupling]
tags: [architecture, design-rules]
status: implemented
created: 2026-07-19
updated: 2026-07-19
---

# Overview
This note explains how source-code dependencies flow through the Eerly HR ERP engine. The core rule is that dependencies must only point inwards: outer layers depend on inner layers, but inner layers must never depend on outer layers.

# Purpose
To prevent coupling and spaghetti code, making sure that business rules (Domain) are decoupled from framework APIs (FastAPI) and storage implementations (SQLAlchemy).

# Problem it Solves
- **Circular Imports:** Solves Python's circular dependency compilation issues by restricting cross-layer imports.
- **Platform Lock-In:** Prevents database or API framework changes from breaking core business computations.

# How it Works
The dependency flow layers are ranked from outer to inner:
1. **API / Routers Layer (Outer):** Depends on Services, Repositories, Domain, and Config.
2. **Services Layer:** Depends on Repositories, Domain, and Config.
3. **Repository Interface Layer:** Depends on Domain.
4. **Domain Layer (Innermost):** Depends on nothing.

To query the database without coupling Services to PostgreSQL:
- Services use abstract Repository interfaces (e.g., in `app/repositories/`).
- The Database layer implements these interfaces (e.g., in `app/database/repositories/`).
- FastAPI's Dependency Injection (`Depends`) injects the concrete Database Repository into the Service at runtime.

# Internal Architecture
- **Inward dependencies:**
  - `app/api/v1/routers/` imports from `app/services/` and `app/domain/`
  - `app/services/` imports from `app/repositories/` and `app/domain/`
  - `app/database/repositories/` imports from `app/repositories/` and `app/database/models/`

# Workflow
At application startup, FastAPI resolves the dependencies:
1. Router declares dependency on service interface.
2. FastAPI resolves the database session dependency (`get_db` session manager).
3. FastAPI instantiates the concrete SQL repository, injecting the database session.
4. FastAPI instantiates the service, injecting the repository instance.
5. Service executes, processes domain exceptions, and returns the serialized result.

# Mermaid Diagram
```mermaid
graph TD
    classDef inner fill:#d4edda,stroke:#28a745,stroke-width:2px;
    classDef middle fill:#fff3cd,stroke:#ffc107,stroke-width:2px;
    classDef outer fill:#f8d7da,stroke:#dc3545,stroke-width:2px;

    API[app.api.v1.routers]:::outer -->|Imports| SVC[app.services]:::middle
    SVC -->|Imports| REPI[app.repositories]:::middle
    SVC -->|Imports| DOM[app.domain]:::inner
    REPI -->|Imports| DOM
    
    DBR[app.database.repositories]:::outer -->|Implements| REPI
    DBR -->|Imports| DB[app.database.models]:::outer
```

# Code Walkthrough
- `app/api/v1/routers/auth.py`: Employs FastAPI dependencies like `Depends(get_db)` to resolve DB sessions and pass them to service wrappers.
- `app/database/repositories/auth.py`: Implements the user retrieval methods defined in the domain repository contract.
- `app/repositories/`: Python interfaces containing protocol methods.

# Best Practices
- **Inject DB sessions:** Never instantiate `SessionLocal()` directly inside services. Always accept a database session object via Dependency Injection.
- **Reference protocols:** Services should annotate parameters with abstract repository interfaces, not concrete SQL-binding classes.

# Common Mistakes
- **Domain importing models:** Writing `from app.database.models.hr import Leave` inside `app/domain/entities/exceptions.py` violates the inner dependency rule.
- **Routers returning SQLAlchemy instances:** Returning raw database models from router endpoints instead of converting them to Pydantic schemas can cause serialization errors.

# Performance Notes
- **Resolution Overhead:** FastAPI resolves dependency functions dynamically at request time. Keeps overhead negligible by using connection pool caching.

# Security Notes
- **Scoped Context:** Tenancy variables are stored in Thread-Local Context variables (`contextvars.ContextVar`) to ensure that security filters always resolve context matching the active thread.

# ERP Example
In SAP ABAP development, dependency injection is managed via the BAdI (Business Add-In) framework, where developers define interfaces (enhancements) and inject implementations dynamically, keeping standard ERP cores isolated from custom implementations.

# Related Notes
- [[Clean Architecture]]
- [[Folder Structure]]
- [[Dependency Injection]]

# Tags
#architecture #dependency-inversion #clean-code #fastapi
\"\"\"

# 6. Request Lifecycle.md
notes["Request Lifecycle.md"] = """---
title: Request Lifecycle
aliases: [Request Pipeline, API Lifecycle]
tags: [architecture, runtime, request]
status: implemented
created: 2026-07-19
updated: 2026-07-19
---

# Overview
This note outlines the journey of an HTTP request sent to the Eerly HR ERP engine, detailing the steps from network entry to the returned response.

# Purpose
To explain the processing order of middlewares, authentication checks, business service commands, transaction handling, and security filters.

# Problem it Solves
- **Spaghetti Workflows:** Unifies tracking, validation, rate-limiting, and error mapping into a predictable pipeline.
- **Transaction Leakage:** Guarantees database transactions are committed on success or rolled back on failure.

# How it Works
1. **Network Layer:** Client triggers a request (e.g. `POST /api/v1/hr/leaves`).
2. **Middleware Pipeline:**
   - **CorrelationMiddleware:** Generates or passes a request correlation ID (`X-Correlation-ID`) into context.
   - **Telemetry Middleware:** Measures start/stop timings and registers request counters for Prometheus metrics.
   - **CORS Middleware:** Checks origins and headers.
3. **Routing & Injection:** FastAPI resolves endpoint route and triggers dependencies:
   - **Rate Limiter:** Checks Redis (or in-memory fallback) to block requests if IP thresholds are exceeded.
   - **Auth Check:** Validates JWT access token (or Machine-to-Machine API key).
   - **Tenancy Context:** Decodes token and sets current employee and tenant `organization_id` inside Thread-Local Context.
4. **Service Execution:** Route invokes Service commands (e.g. `create_leave`).
5. **Security Filter:** SQL queries automatically join active filters (`apply_employee_security_filter`) limiting results.
6. **Transaction Termination:** Database commits the session on success.
7. **Response Serialization:** Schema serializes models to JSON and outputs HTTP responses.

# Internal Architecture
- **Middlewares:** `app/api/v1/middleware/correlation.py` & `app/telemetry/configure.py`
- **Routing & Registry:** `app/api/main.py`
- **Security Interceptor:** `app/security/context.py`
- **Session Injection:** `app/database/session/session.py`

# Workflow
```
[Client Request]
       │
       ▼
 ┌───────────┐
 │Middleware │ (Correlation, CORS, Telemetry)
 └─────┬─────┘
       │
       ▼
 ┌───────────┐
 │FastAPI Dep│ (Rate Limiting, Auth Validation, Tenancy Setting)
 └─────┬─────┘
       │
       ▼
 ┌───────────┐
 │Service Run│ (Enforces Business Rules, Triggers DB queries)
 └─────┬─────┘
       │
       ▼
 ┌───────────┐
 │SQL Filters│ (Applies Tenancy & Row-level constraints)
 └─────┬─────┘
       │
       ▼
 ┌───────────┐
 │Transaction│ (Commit on success / Rollback on error)
 └─────┬─────┘
       │
       ▼
[Response Output]
```

# Mermaid Diagram
```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant MW as Middlewares
    participant RT as API Router (FastAPI)
    participant SVC as Service (stubs.py)
    participant SEC as Security Filter (context.py)
    participant DB as Postgres Database

    Client->>MW: HTTP POST /leaves
    Note over MW: Inject X-Correlation-ID & track metrics
    MW->>RT: Route Request
    Note over RT: Validate JWT & Set Tenancy Context
    RT->>SVC: Call create_leave()
    SVC->>DB: Query balance/history
    Note over DB: apply_employee_security_filter limits rows
    DB-->>SVC: Return query results
    SVC->>SVC: Check business constraints
    SVC->>DB: Save Leave record (Pending)
    Note over DB: Database transaction commit
    SVC-->>RT: Return Leave object
    RT-->>Client: HTTP 201 Response
```

# Code Walkthrough
- `app/api/main.py`: Setup exception handlers mapping domain exceptions to HTTP statuses (e.g. `EntityNotFoundException` mapped to `404 Not Found`).
- `app/api/v1/middleware/correlation.py`: Intercepts calls, checks for headers, and sets the context variable.
- `app/database/session/session.py`: `get_db` generator yields a session context and closes it after router execution.

# Best Practices
- **Transactional Consistency:** Keep all database mutation requests strictly inside the service transactions to avoid database partial writes.
- **Telemetry Exclusions:** Do not track Prometheus `/metrics` or Kubernetes health probes (`/health/liveness`) in audit telemetry.

# Common Mistakes
- **Unregistered Exception Handlers:** Forgetting to map a new custom Domain Exception in `app/api/main.py` causes unhandled exceptions to return generic `500 Internal Server Error` messages.
- **Context Leakage:** Not resetting context variables between async requests can cause data leaks across requests (FastAPI handled automatically when using contextvars).

# Performance Notes
- **Early Rejections:** Authentication and rate limit dependencies execute before database sessions are opened, preserving server connections.

# Security Notes
- **Rate Limiting:** Protects the endpoints from credential stuffing and denial of service attacks by returning HTTP `429 Too Many Requests`.

# ERP Example
In Oracle Fusion ERP, HTTP requests hit the Oracle WebTier (OHS), pass through WebGate (Oracle Access Manager) for authentication, map to ADF/SOA service components, execute JDBC queries within transactional boundaries, and return response payloads, mirroring the middleware and routing pipeline.

# Related Notes
- [[System Architecture]]
- [[Clean Architecture]]
- [[Authentication]]
- [[Middleware]]

# Tags
#architecture #runtime #http #request-flow
\"\"\"

# Write all notes
for filename, content in notes.items():
    filepath = os.path.join(vault_dir, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Successfully wrote: {filename}")
