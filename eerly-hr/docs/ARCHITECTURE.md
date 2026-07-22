# Eerly HR — Backend Architecture Specification

Eerly HR is an independent, enterprise-grade, multi-tenant HR and Payroll ERP engine built on **Clean/Hexagonal Architecture**, incorporating Domain-Driven Design (DDD) principles, dynamic multi-tier security filtering, a swappable statutory Compliance Pack system, and an integrated Aegra AI intelligence layer.

---

## 1. System Overview

Eerly HR is designed to run either as a standalone ERP core or as a multi-tenant SaaS backend powering human capital management across international jurisdictions.

### High-Level Architectural Layers

The system is organized into four strictly separated architectural layers:

1. **Presentation Layer (`app/api/`)**: FastAPI REST routers, OpenAPI contracts, request validation, and HTTP middleware.
2. **Application Layer (`app/services/`, `app/permissions/`, `app/validation/`)**: Command handlers, query services, write pipeline orchestration, authorization policy evaluation, and event dispatching.
3. **Domain Layer (`app/domain/`)**: Aggregates, entities, value objects, domain events, business exception hierarchies, and domain logic.
4. **Infrastructure Layer (`app/database/`, `app/security/`, `app/ai/`, `app/integrations/`)**: SQLAlchemy ORM models, repository implementations, PostgreSQL persistence, Redis cache/distributed locking, Qdrant vector memory, Fernet encryption, and Aegra AI background scheduling.

### Architecture & Request Flow Diagram

```mermaid
graph TD
    Client[HTTP Client / Frontend / External System] -->|REST Request / JWT Header| Middleware[API Gateway / FastAPI Router Layer]
    
    subgraph Presentation Layer
        Middleware --> Router[API Routers: app/api/v1/routers/*]
        Router --> AuthCheck[Authentication & Context Setup: app/security/context.py]
    end

    subgraph Application Layer
        Router -->|Delegates to| Service[Service Layer: app/services/*]
        Service -->|Calls| Pipeline[Write Pipeline: execute_write_pipeline in app/services/pipeline.py]
        Pipeline -->|1. Input & Business Validation| Val[Validation Engine]
        Pipeline -->|2. Check Permission| SecurityGate[RBAC Check: actor.has_permission]
        Pipeline -->|3. Check Entitlement| PlanGate[Plan Entitlement: PLAN_FEATURES in plan_config.py]
        Pipeline -->|4. Audit Log Entry| AuditService[Audit Logging: app/security/audit/service.py]
    end

    subgraph Domain Layer
        Pipeline -->|5. Domain Logic & State Transition| DomainEntities[Domain Models & Entities: app/domain/*]
        Pipeline -->|6. Event Trigger| EventDispatcher[Event Dispatcher: app/services/events/dispatcher.py]
    end

    subgraph Infrastructure & Persistence Layer
        Pipeline -->|7. Execute Savepoint & DB Transaction| Repo[Base Repository / SQLAlchemy Session: app/database/*]
        Repo -->|RLS Query Filter| SecurityFilter[apply_employee_security_filter in app/security/context.py]
        SecurityFilter -->|SQL Queries| Postgres[(PostgreSQL DB: eerly_hr)]
        AuditService --> Postgres
        Service -->|Cache / Rate Limit / Locks| Redis[(Redis: rate_limit / locks)]
        
        subgraph Aegra AI & Intelligence
            AegraAgent[Aegra AI Agent: app/ai/agent.py] -->|Semantic Memory| Qdrant[(Qdrant Vector DB)]
            AegraAgent -->|Tool Calls| Service
            AegraScheduler[Aegra Background Scheduler: app/ai/scheduler.py] -->|Runs Jobs via| Service
        end
    end
```

---

## 2. Core Architectural Patterns

### A. Clean / Hexagonal Architecture
The application maintains strict inward dependency flow:
- Core domain entities (`app/database/models/` and `app/domain/entities/`) do not import from presentation or external framework layers.
- Infrastructure dependencies (SQLAlchemy ORM, Redis, Qdrant) are injected via FastAPI dependencies (`app/api/v1/dependencies/`) or context variables (`app/security/context.py`).

### B. Repository Pattern
Data access is abstracted using base repositories (`app/database/repositories/base.py` and `app/database/repositories/`).
- `BaseRepository[ModelType]`: Enforces standardized CRUD operations (`get`, `list`, `create`, `update`, `delete`).
- `BaseDBModel` (`app/database/models/base.py`): Base SQLAlchemy class for all entities, automatically supplying primary key `id` (UUID), `organization_id`, `created_at`, `updated_at`, `created_by`, `updated_by`, optimistic locking `version`, and soft-delete flag `is_deleted`.

### C. The Transaction Write Pipeline
All state-modifying operations across Eerly HR pass through `execute_write_pipeline` defined in [`app/services/pipeline.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/services/pipeline.py). 

The write pipeline executes 11 granular steps inside a transactional unit:

1. **Input Validation (`input_validation_fn`)**: Validates request DTO structure.
2. **Business Validation (`business_validation_fn`)**: Enforces domain invariants (e.g., leave balance limits, salary structure bounds).
3. **Duplicate Detection (`duplicate_detection_fn`)**: Prevents conflicting or duplicate records (e.g., overlapping leave dates, duplicate tax IDs).
4. **Permission Validation**: Verifies `actor.has_permission(permission_name)`. Throws `PermissionDeniedException` (403) on denial.
5. **Entitlement Validation**: Evaluates `entitlement_name` against the organization's subscription tier in `PLAN_FEATURES` ([`app/permissions/plan_config.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/permissions/plan_config.py)). Throws `EntitlementException` (403) on denial.
6. **Approval Validation (`approval_validation_fn`)**: Evaluates multi-step workflow approval requirements.
7. **Nested DB Transaction Savepoint**: Opens `db.begin_nested()`.
8. **Repository Execution (`repository_transaction_fn`)**: Performs database writes and calls `db.flush()`.
9. **Audit Log Creation**: Appends an entry to `audit_logs` using `create_audit_entry`. System jobs set `actor_type="system"` and `actor_id=NULL`.
10. **Commit**: Executes `db.commit()`. On error at any point, calls `db.rollback()`.
11. **Event & Notification Dispatch**: Publishes domain events (`dispatcher.dispatch`) and dispatches in-app notifications (`Notification`).

---

## 3. Multi-Tenancy & Isolation Model

Multi-tenancy and record-level security are enforced at the database query generator layer via `apply_employee_security_filter` in [`app/security/context.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/security/context.py).

### A. Tenant Isolation (`organization_id`)
- Every model inheriting from `BaseDBModel` includes an `organization_id` foreign key referencing `organizations.id`.
- During query execution, `apply_employee_security_filter` automatically injects `model_class.organization_id == current_user.organization_id` into every SQLAlchemy query, preventing cross-tenant data leaks.

### B. Employee-Level Record Scoping
Visibility is dynamically scoped based on user roles and relationships:
- **Administrator (`employee:view_all`)**: Can query all records within their organization.
- **Manager (`employee:view_reports`)**: Can query their own records and records belonging to direct reports in managed departments (`Department.manager_id == current_user.id`).
- **Regular Employee**: Restricted strictly to records where `employee_id == current_user.id`.

### C. Confidentiality-Tier System
Eerly HR classifies records into discrete confidentiality tiers, enforced directly within `apply_employee_security_filter`:

| Confidentiality Tier | Accessible By | Applies To (Modules / Entities) | Enforced Code Reference |
|---|---|---|---|
| **Public** | All authenticated organization members | Basic employee profiles, announcements, peer kudos feed (`HRKudosRecord`) | `app/security/context.py` |
| **Internal** | Employee owner, Manager, Administrator | Standard HR documents (`HRDocument`), expenses (`HRExpenseClaim`), travel requests (`HRTravelRequest`) | `app/security/context.py` |
| **Restricted** | Employee owner, Administrator / Recruiter | Payslips (`HRPayslip`), salary structures (`HRSalaryStructure`), job offers (`HROffer`), background checks (`HRBackgroundVerificationCheck`), custom fields | `app/security/context.py` |
| **Health & Safety** | Employee owner, Health & Safety Officer | Occupational health cases (`HROccupationalHealthCase`), rehab cases (`HRRehabCase`), return-to-work plans (`HRReturnToWorkPlan`), EAP referrals (`HREAPReferral`), fitness certs (`HRFitnessForDutyCertification`). **Hidden from direct managers and standard HR admins.** | `app/security/context.py:L403` |
| **POSH & Ethics** | Employee owner, Assigned Committee Members, Ethics/Compliance Officer | POSH complaints (`HRPoshComplaint`), grievances (`HRGrievance`), ER cases (`HRERCase`), investigation records (`HRInvestigationRecord`), whistleblower reports (`HRWhistleblowerReport`). **Hidden from direct managers.** | `app/security/context.py:L453`- **Position Management & Compensation Planning**: Budgeted position slots (`HRPosition`), position occupancy history (`HRPositionAssignment`), merit review cycles (`HRCompCycle`), budget pool allocations (`HRCompBudgetPool`), and manager salary increase recommendations (`HRMeritRecommendation`).
- **Succession Planning**: Critical position flagging, successor pools (`HRSuccessionPool`), candidates (`HRSuccessorCandidate`) with 9-box talent grid placement and development plan linkage, succession reviews (`HRSuccessionReview`), and bench strength risk reporting.
- **People Analytics & DEI Reporting**: Parameterized aggregate workforce dashboards (`/api/v1/analytics/headcount`, `/turnover`, `/succession-rollup`, `/compensation`, `/compliance`). Includes DEI reporting shell (`/api/v1/analytics/dei`) returning explicit status `"no_data_collected"` pending a governance and legal consent decision (demographic data collection intentionally not implemented).
- **LMS Depth & Certifications**: Structured courses (`HRCourse`) with mandatory compliance flags, delivery mode, and document/URL references; course enrollments (`HRCourseEnrollment`) with skills auto-updating; certifications (`HRCertification`, `HREmployeeCertification`) with automated validity period expiry computation.
- **Open Enrollment & Life Events Engine**: Benefit plan year and open enrollment windows (`HRBenefitPlan`), life event reporting (`HRBenefitLifeEvent`) opening 30-day special enrollment windows, and strict window validation (`validate_enrollment_window`). |
| **LOA Protected** | Employee owner, Direct Manager (dates/status only), HR/H&S Officer (full) | Leave of Absence cases (`HRLoaCase`), extensions (`HRLoaExtension`), documentation (`HRLoaDocumentation`). Manager views mask medical types and documents. | `app/security/context.py:L716` |

---

## 4. Compliance Pack Architecture

The Compliance Pack system (`app/database/models/compliance_pack.py` and `app/services/jurisdiction_resolver.py`) decouples statutory rules, statutory tax slabs, leave entitlements, and filing forms from core business logic.

```mermaid
classDiagram
    class HRLegalEntity {
        +UUID id
        +UUID organization_id
        +string entity_name
        +string country_code
        +string state_province
        +string tax_registration_number
    }

    class HRCompliancePack {
        +UUID id
        +UUID organization_id
        +string pack_name
        +string country_code
        +date effective_from
        +date effective_to
    }

    class HRPackStatutoryRule {
        +UUID id
        +UUID pack_id
        +string rule_type
        +json rule_definition
    }

    class HRPackLeaveType {
        +UUID id
        +UUID pack_id
        +string leave_type_name
        +integer statutory_minimum
        +boolean is_mandatory
    }

    class HRPackFilingTemplate {
        +UUID id
        +UUID pack_id
        +string form_name
        +string filing_frequency
        +json template_schema
    }

    HRLegalEntity "1" -- "0..*" HRCompliancePack : resolves pack by country_code
    HRCompliancePack "1" -- "0..*" HRPackStatutoryRule : contains
    HRCompliancePack "1" -- "0..*" HRPackLeaveType : defines
    HRCompliancePack "1" -- "0..*" HRPackFilingTemplate : specifies
```

### Jurisdiction Resolver (`app/services/jurisdiction_resolver.py`)
`JurisdictionResolver` acts as the single source of truth for resolving statutory rules during payroll runs, leave applications, and compliance filings:
1. **Country Resolution**: Inspects employee's assigned `HRLegalEntity.country_code` (defaults to `"IN"`).
2. **Pack Resolution**: Queries `HRCompliancePack` matching `country_code`, falling back to global/system packs (`organization_id IS NULL`).
3. **Rule Extraction**: Retrieves JSON rule definitions (`HRPackStatutoryRule`) for EPF, ESI, TDS, PT (Professional Tax state slabs), LWF (Labour Welfare Fund), and Bonus Act.
4. **Location Resolution**: Dynamically resolves state-specific Professional Tax (PT) and LWF rates based on employee's `work_location` (e.g., Maharashtra vs. Karnataka).

### Adding a Second Country Compliance Pack (e.g., US, UK, Singapore)
To add a new country's statutory compliance pack without modifying core engine logic:
1. Create an `HRLegalEntity` record with `country_code = 'US'` (or `'GB'`, `'SG'`).
2. Create an `HRCompliancePack` record with `country_code = 'US'`.
3. Insert `HRPackStatutoryRule` records defining local statutory parameters (e.g., FICA/Medicare rates, Federal tax bracket JSONs, 401(k) limits).
4. Insert `HRPackLeaveType` records specifying statutory minimums (e.g., FMLA 12 weeks unpaid).
5. Insert `HRPackFilingTemplate` records (e.g., Form W-2, Form 941).

---

## 5. Aegra AI Layer

The Aegra AI layer provides natural language HR assistance and automated background processing.

### A. Aegra ReAct Agent (`app/ai/agent.py`)
The `AegraAgent` processes natural language user queries using an intent classification loop:
- **Tool-Calling Restriction**: Aegra agents **can only call Service layer methods** (`app/services/stubs.py`), which enforce standard write pipelines and permission checks. Agents cannot issue direct SQL queries or bypass security gates.
- **Restricted Data Safety Interceptor**: `AegraAgent.process_query` scans incoming query text against sensitive keywords (`medical`, `health case`, `rehab`, `eap`, `grievance`, `disciplinary`, `investigation`, `whistleblower`, `posh`, `breach`).
- **Escalation Protocol**: If sensitive keywords match, Aegra **denies context access**, automatically creates an `HRHelpdeskTicket` with category `"Restricted Data Inquiry"`, sets status to `"Escalated"`, and responds with a security boundary message.

Excluded modules from direct AI access:
- Health & Safety Medical / Rehab / EAP (`app/database/models/health_safety.py`)
- Employee Relations Grievances / Disciplinary / Whistleblower (`app/database/models/employee_relations.py`)
- POSH Complaints & Committee Records (`app/database/models/talent_lifecycle_compliance.py`)
- DPDP Consent & Breach Logs (`app/database/models/talent_lifecycle_compliance.py`)

### B. Conversation Memory via Qdrant (`app/ai/memory/qdrant_memory.py`)
- User queries and intent responses are embedded into 384-dimensional vector space (`get_dummy_vector` in `agent.py`) and stored in Qdrant collections payload-scoped by `organization_id`.
- Past context search is executed before intent resolution to provide conversational continuity.

---

## 6. Functional Module Map

Every implemented router group registered in [`app/api/main.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/api/main.py):

| Module Name | Router Source File | Primary Domain Entities | System Role & Scope |
|---|---|---|---|
| **Health Probes** | `health.py` | None | Liveness (`/health/liveness`), Readiness (`/health/readiness`), Prometheus Metrics |
| **Core HR** | `core.py` | `Organization`, `Location`, `Department`, `Designation`, `Shift`, `Employee` | Core org structure, employee lifecycle, location mapping |
| **Auth & Identity** | `auth.py` | `Permission`, `Role`, `Employee`, `UserSession` | OAuth2, JWT issuance, password hashing, RBAC assignment |
| **HR Operations** | `hr_ops.py` | `Attendance`, `Leave`, `Holiday`, `Notification` | Attendance tracking, leave requests, balance accruals |
| **Talent & Training** | `talent.py` | `Training`, `TrainingEnrollment`, `Asset` | Training catalog, asset assignments |
| **Documents** | `documents.py` | `HRDocument`, `HRDocumentVersion`, `HRDocumentAccessLog` | Secure document vault, versioning, access logging |
| **Travel** | `travel.py` | `HRTravelRequest`, `HRPerDiemPolicy` | Pre-travel approvals, per-diem rules |
| **Expenses** | `expenses.py` | `HRExpenseClaim`, `HRExpenseLineItem`, `HRExpensePolicyFlag`, `HRCorporateCardTransaction` | Reimbursements, policy flag violations, card reconciliation |
| **Payroll Engine** | `payroll.py` | `HRSalaryStructure`, `HRPayrollRun`, `HRPayslip`, `HRCompensationRevision`, `HRGarnishment` | Gross-to-net calculations, statutory deductions, payslip generation |
| **Recruiting / ATS** | `recruiting.py` | `HRJobRequisition`, `HRJobPosting`, `HRCandidate`, `HRInterview`, `HRInterviewScorecard`, `HROffer` | Requisition approval, job postings, scorecards, candidate conversion |
| **Onboarding** | `onboarding.py` | `HROnboardingTemplate`, `HROnboardingInstance`, `HROnboardingInstanceTask` | New hire checklists, buddy assignments |
| **Offboarding** | `offboarding.py` | `HROffboardingTemplate`, `HROffboardingInstance`, `HRExitInterview` | Separation clearance, exit interview logging |
| **Performance (360)**| `performance.py` | `HRReviewCycle`, `HRGoal`, `HRFeedbackEntry`, `HRReviewResponse`, `HRCalibrationAdjustment`, `HRPIP` | Cascading OKRs, 360 review cycles, PIP tracking |
| **Health & Safety** | `health_safety.py` | `HRSafetyIncident`, `HROccupationalHealthCase`, `HRRehabCase`, `HRReturnToWorkPlan`, `HREAPReferral` | Incidents, RTW plans, EAP referrals (Strict H&S Officer RLS) |
| **Employee Relations**| `employee_relations.py`| `HRGrievance`, `HRERCase`, `HRDisciplinaryAction`, `HRWhistleblowerReport` | Confidential grievances, whistleblower intake, investigation logs |
| **Compliance Calendar**| `employee_relations.py`| `HRComplianceObligation`, `HRComplianceCompletion`, `HRWorkAuthorizationRecord` | Statutory obligations, right-to-work expiries |
| **Analytics & Extensions**| `analytics_engagement.py`| `HRSurveyDefinition`, `HRSurveyResponse`, `HRKudosRecord`, `HRHelpdeskTicket`, `HRVisaRecord`, `HRBenefitEnrollment`, `HRContingentWorker`, `HRFleetVehicle` | Anonymous surveys, peer kudos, helpdesk, mobility, fleet, contingent workforce |
| **Extensions** | `extensions.py` | `HRVisaRecord`, `HRRelocationRequest`, `HRBenefitPlan`, `HRFleetVehicle` | Mobility, relocation, benefit plans, fleet maintenance |
| **Compliance Pack** | `compliance_pack.py` | `HRLegalEntity`, `HREmployeeStatutoryID`, `HRCompliancePack`, `HRPackStatutoryRule`, `HRPackLeaveType` | India/Global statutory packs, statutory IDs, wage registers |
| **Talent Compliance**| `talent_compliance.py`| `HRPoshCommitteeMember`, `HRPoshComplaint`, `HRContractLabourEngagement`, `HRDpdpConsentRecord`, `HRJobGrade`, `HRSkill`, `HRBackgroundVerificationCheck` | POSH committee/complaints, CLRA tracking, DPDP consent, skills taxonomy, BGV |
| **Leave of Absence** | `loa.py` | `HRLoaCase`, `HRLoaDocumentation`, `HRLoaExtension` | Extended LOA cases, medical docs, extension approvals |
| **Admin Config** | `admin_config.py` | `HRCustomFieldDefinition`, `HRCustomFieldValue`, `HRApprovalChainDefinition`, `HRIntegrationConfig` | Custom schema fields, multi-tier approval chains, integrations |
| **Scale Features** | `scale_features.py` | `HRSalaryAdvanceRequest`, `HREarnedWageAccessRecord`, `HREmployeeLoan`, `HRWorkforceTransfer`, `HRAlumniRecord`, `HRInternalOpportunity` | Earned wage access, loans, workforce transfers, alumni network, talent marketplace |
| **AI Agent Interface**| `system.py` | None | Natural language AI query endpoint (`POST /ai/query`), manual job trigger |

---

## 7. Security Architecture

### A. Authentication & Tokens
- **User Authentication**: OAuth2 Bearer token scheme with JSON Web Tokens (JWT) using `HS256` algorithm (`app/security/authentication/oauth2.py`).
- **M2M Authentication**: Service-to-service integration uses API Key header `X-API-Key` (`validate_api_key` in `app/security/rate_limit.py`).

### B. RBAC & Entitlement Gating
- Roles (`Administrator`, `Manager`, `Employee`, `Health & Safety Officer`, `Ethics/Compliance Officer`, `Recruiter`) are mapped to granular permissions (`app/database/models/auth.py`).
- Subscription plan tiers (`Starter`, `Pro`, `Enterprise`) enforce feature entitlements via `PLAN_FEATURES` in [`app/permissions/plan_config.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/permissions/plan_config.py).

### C. Field-Level Encryption at Rest
- Sensitive statutory identification numbers (PAN, UAN, Aadhaar, SSN) are encrypted before storage using 256-bit Fernet symmetric encryption ([`app/security/encryption/sensitive.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/security/encryption/sensitive.py)).

### D. Rate Limiting & Brute-Force Protection
- **Sliding Window Rate Limiter**: Implemented using Redis sorted sets (`ZADD`/`ZRANGEBYSCORE`) falling back to an in-memory sliding window (`app/security/rate_limit.py`).
- **Brute-Force Protection**: Locks accounts/IPs after 5 consecutive failed login attempts (`record_login_failure` / `is_blocked`).

---

## 8. Background Jobs Architecture

Background tasks are orchestrated by the in-process **Aegra Background Scheduler** (`app/ai/scheduler.py`) running within FastAPI's async lifespan context manager.

### Distributed Locking Mechanism
To prevent duplicate job execution across multi-instance API deployments, every job invokes `acquire_lock(job_name, expire_seconds=300)` ([`app/security/lock.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/security/lock.py)):
- **Redis Lock**: Executes `r_client.set(f"lock:{job_name}", "locked", nx=True, ex=300)`. If another worker holds the key, the job exits immediately with status `"skipped"`.
- **In-Memory Fallback**: If Redis is offline, uses an in-memory lock dictionary with TTL timestamp tracking.

### Complete Aegra Scheduled Jobs Inventory (28 Jobs)

| Job Key | Schedule Interval | Action Handler Function | Audit Action Code | Purpose |
|---|---|---|---|---|
| `reconcile_attendance` | 24 Hours | `reconcile_attendance` | `JOB_RUN_ATTENDANCE_RECONCILE_SUCCESS` | Auto-clocks out missing attendance records from prior day |
| `accrue_leave_balances` | 30 Days | `accrue_leave_balances` | `JOB_RUN_LEAVE_ACCRUAL_SUCCESS` | Accrues monthly leave entitlements for active employees |
| `send_leave_reminders` | 24 Hours | `send_leave_reminders` | `JOB_RUN_LEAVE_REMINDERS_SUCCESS` | Alerts managers of pending leave requests |
| `check_asset_expiries` | 24 Hours | `check_asset_expiries` | `JOB_RUN_ASSET_EXPIRIES_SUCCESS` | Flags company assets due for return or servicing |
| `trigger_performance_cycle` | 90 Days | `trigger_performance_cycle` | `JOB_RUN_PERFORMANCE_CYCLE_SUCCESS` | Initializes quarterly performance review cycles |
| `check_document_expiries` | 24 Hours | `check_document_expiries` | `JOB_RUN_DOCUMENT_EXPIRIES_SUCCESS` | Alerts employees of expiring ID/visa documents |
| `expense_approval_reminder` | 24 Hours | `expense_approval_reminder` | `JOB_RUN_EXPENSE_APPROVAL_REMINDER_SUCCESS` | Reminds approvers of unapproved expense claims older than 3 days |
| `payroll_run_reminder` | 24 Hours | `payroll_run_reminder` | `JOB_RUN_PAYROLL_RUN_REMINDER_SUCCESS` | Reminds payroll admins of upcoming monthly cutoff |
| `stale_candidate_reminder` | 24 Hours | `stale_candidate_reminder` | `JOB_RUN_STALE_CANDIDATE_REMINDER_SUCCESS` | Alerts recruiters of candidates stuck in pipeline > 14 days |
| `offer_expiry_check` | 24 Hours | `offer_expiry_check` | `JOB_RUN_OFFER_EXPIRY_CHECK_SUCCESS` | Auto-expires unaccepted job offers past start date |
| `onboarding_task_overdue_reminder_task` | 24 Hours | `onboarding_task_overdue_reminder_task` | `JOB_RUN_ONBOARDING_TASK_OVERDUE_REMINDER_SUCCESS` | Alerts new hires and buddies of overdue onboarding tasks |
| `review_response_reminder_task` | 24 Hours | `review_response_reminder_task` | `JOB_RUN_REVIEW_RESPONSE_REMINDER_SUCCESS` | Reminds reviewers of pending 360 review questionnaires |
| `return_to_work_checkin_reminder_task` | 24 Hours | `return_to_work_checkin_reminder_task` | `JOB_RUN_RETURN_TO_WORK_CHECKIN_REMINDER_SUCCESS` | Alerts H&S Officers of RTW milestone check-ins |
| `compliance_obligation_reminder_task` | 24 Hours | `compliance_obligation_reminder_task` | `JOB_RUN_COMPLIANCE_OBLIGATION_REMINDER_SUCCESS` | Reminds HR/Admins of compliance filings due within 7 days |
| `work_authorization_expiry_check_task` | 24 Hours | `work_authorization_expiry_check_task` | `JOB_RUN_WORK_AUTHORIZATION_EXPIRY_CHECK_SUCCESS` | Alerts employees of work authorization expiries within 30 days |
| `visa_expiry_check_task` | 24 Hours | `visa_expiry_check_task` | `JOB_RUN_VISA_EXPIRY_CHECK_SUCCESS` | Alerts employees/HR of visa expiries within 30 days |
| `contract_expiry_check_task` | 24 Hours | `contract_expiry_check_task` | `JOB_RUN_CONTRACT_EXPIRY_CHECK_SUCCESS` | Alerts HR of contractor SOW end dates within 14 days |
| `benefits_enrollment_window_reminder_task` | 24 Hours | `benefits_enrollment_window_reminder_task` | `JOB_RUN_BENEFITS_ENROLLMENT_WINDOW_REMINDER_SUCCESS` | Reminds employees of benefit open enrollment closing in 5 days |
| `statutory_filing_reminder_task` | 24 Hours | `statutory_filing_reminder_task` | `JOB_RUN_STATUTORY_FILING_REMINDER_SUCCESS` | Alerts admins of Form 24Q / ECR filing deadlines |
| `posh_inquiry_deadline_reminder_task` | 24 Hours | `posh_inquiry_deadline_reminder` | `JOB_RUN_POSH_DEADLINE_REMINDER_SUCCESS` | Alerts POSH committee of 90-day inquiry statutory deadlines |
| `background_verification_pending_reminder_task` | 24 Hours | `background_verification_pending_reminder` | `JOB_RUN_BGV_PENDING_REMINDER_SUCCESS` | Alerts recruiters of BGV checks pending > 14 days |
| `loa_extension_reminder_task` | 24 Hours | `loa_extension_reminder` | `JOB_RUN_LOA_EXTENSION_REMINDER_SUCCESS` | Alerts HR/H&S of LOA cases ending within 7 days |
| `loan_recovery_reminder_task` | 24 Hours | `loan_recovery_reminder` | `JOB_RUN_LOAN_RECOVERY_REMINDER_SUCCESS` | Flags employee loans due for monthly payroll recovery |
| `alumni_reengagement_check_task` | 24 Hours | `alumni_reengagement_check` | `JOB_RUN_ALUMNI_REENGAGEMENT_CHECK_SUCCESS` | Triggers alumni re-engagement outreach campaigns |
| `comp_cycle_pending_recommendations_reminder_task` | 24 Hours | `comp_cycle_pending_recommendations_reminder_task` | `JOB_RUN_COMP_CYCLE_REMINDER_SUCCESS` | Alerts managers of unsubmitted merit recommendations before cycle effective date |
| `succession_pool_stale_review_reminder_task` | 24 Hours | `succession_pool_stale_review_reminder_task` | `JOB_RUN_SUCCESSION_STALE_REVIEW_REMINDER_SUCCESS` | Alerts HR/Admins of succession pools unreviewed for over 12 months |
| `certification_expiry_check_task` | 24 Hours | `certification_expiry_check_task` | `JOB_RUN_CERTIFICATION_EXPIRY_CHECK_SUCCESS` | Flags employee certifications expiring in 30 days and notifies employee |
| `mandatory_training_overdue_reminder_task` | 24 Hours | `mandatory_training_overdue_reminder_task` | `JOB_RUN_MANDATORY_TRAINING_OVERDUE_SUCCESS` | Flags overdue mandatory course enrollments and notifies employee and manager |

---

## 9. Deployment Architecture

### Docker Infrastructure Services ([`docker-compose.yml`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/docker-compose.yml))

```mermaid
graph LR
    subgraph Host Machine
        API_Port[Port 8060] --> Container_API[eerly-hr-api: FastAPI]
        DB_Port[Port 5433] --> Container_DB[eerly-hr-db: PostgreSQL 15]
        Redis_Port[Port 6381] --> Container_Redis[eerly-hr-cache: Redis 7]
        Qdrant_Port[Port 6334] --> Container_Qdrant[eerly-hr-qdrant: Qdrant Vector Store]
    end
```

| Service Container Name | Image | Internal Port | Host-Mapped Port | Purpose / Notes |
|---|---|---|---|---|
| `eerly-hr-api` | Built via `docker/Dockerfile` | 8060 | **8060** | FastAPI application & Aegra background scheduler. Host port 8060 pinned to avoid clashing with port 8000. |
| `eerly-hr-db` | `postgres:15-alpine` | 5432 | **5433** | PostgreSQL database (`eerly_hr`). Host port 5433 mapped to avoid clashing with local Postgres instances. |
| `eerly-hr-cache` | `redis:7-alpine` | 6379 | **6381** | Redis cache, rate limiting, and Aegra scheduler distributed locks. |
| `eerly-hr-qdrant` | `qdrant/qdrant:latest` | 6333 | **6334** | Vector database for Aegra conversation memory embeddings. |

### Dependency Management via `uv`
Eerly HR relies strictly on `uv` ([`pyproject.toml`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/pyproject.toml)) for deterministic virtual environment creation and package locking (`uv.lock`):
- Install & Sync dependencies: `uv sync`
- Execute migrations: `uv run alembic upgrade head`
- Run test suite: `uv run pytest`
- Start local API dev server: `uv run uvicorn app.api.main:app --host 0.0.0.0 --port 8060 --reload`
