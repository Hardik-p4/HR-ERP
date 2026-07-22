# Eerly HR — Database Architecture & Schema Reference

This document provides a comprehensive database specification for Eerly HR, generated directly from the current set of SQLAlchemy models (`app/database/models/`) and Alembic schema migrations (`database/migrations/versions/`).

---

## 1. Database Design Conventions

All tables in Eerly HR conform to strict architectural conventions defined in `BaseDBModel` ([`app/database/models/base.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/database/models/base.py)):

### Standard Audit & Concurrency Columns

| Column | Type | Nullable | Index | Purpose & Architectural Rationale |
|---|---|---|---|---|
| `id` | `UUID` | No | Primary Key | Universally unique identifier generated via `uuid4`. Avoids auto-increment ID enumeration security vulnerabilities. |
| `organization_id` | `UUID` | Yes | Indexed | Multi-tenant isolation boundary foreign key referencing `organizations.id`. Nullable only on system/global models. |
| `created_at` | `DateTime(tz=True)` | No | No | UTC creation timestamp. |
| `updated_at` | `DateTime(tz=True)` | No | No | UTC last-modified timestamp, automatically updated via `onupdate`. |
| `created_by` | `UUID` | Yes | No | Actor ID (`Employee.id`) who created the record. |
| `updated_by` | `UUID` | Yes | No | Actor ID (`Employee.id`) who last updated the record. |
| `version` | `Integer` | No | No | Optimistic locking counter. Starts at `1` and increments on every `touch()` call to detect concurrent edit collisions (`ConcurrencyException`). |
| `is_deleted` | `Boolean` | No | Indexed | Soft-delete flag (default `False`). Hard deletes are forbidden across business tables to preserve financial and audit integrity. |

### Scoping & Jurisdiction Conventions
1. **Multi-Tenant Scoping**: All queries append `WHERE organization_id = :org_id AND is_deleted = false` enforced automatically by `apply_employee_security_filter` ([`app/security/context.py`](file:///c:/Users/Dell/Desktop/ERP/eerly-hr/app/security/context.py)).
2. **Compliance Pack Linkage**: Employees link to legal entities (`Employee.legal_entity_id -> hr_legal_entities.id`). `JurisdictionResolver` resolves statutory tax slabs, PF/ESI rates, and leave policies by joining `hr_legal_entities.country_code` to `hr_compliance_packs`.

---

## 2. High-Level Area Architecture Diagram

```mermaid
graph TD
    subgraph Core HR & Identity
        Org[organizations] --- Emp[employees]
        Emp --- Dept[departments]
        Emp --- Desg[designations]
        Emp --- Loc[locations]
    end

    subgraph Payroll & Compliance Pack
        LE[hr_legal_entities] --- CP[hr_compliance_packs]
        CP --- Rules[hr_pack_statutory_rules]
        Emp --- Sal[hr_salary_structures]
        Sal --- Run[hr_payroll_runs]
        Run --- Slip[hr_payslips]
    end

    subgraph Talent Lifecycle & ATS
        Req[hr_job_requisitions] --- Cand[hr_candidates]
        Cand --- Off[hr_offers]
        Off --- Onb[hr_onboarding_instances]
        Emp --- Perf[hr_review_instances]
    end

    subgraph Risk, Safety & Relations
        Emp --- Incident[hr_safety_incidents]
        Emp --- Grievance[hr_grievances]
        Emp --- POSH[hr_posh_complaints]
        Emp --- LOA[hr_loa_cases]
    end

    subgraph Extensions & Enterprise Scale
        Emp --- Expense[hr_expense_claims]
        Emp --- Doc[hr_documents]
        Emp --- Loan[hr_employee_loans]
        Emp --- Survey[hr_survey_responses]
    end

    Org --> LE
    Emp --> Sal
    Emp --> Cand
    Emp --> Incident
    Emp --> Expense
```

---

## 3. Entity-Relationship Diagrams by Functional Area

### Area A: Core HR & Identity

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ LOCATIONS : "has"
    ORGANIZATIONS ||--o{ DEPARTMENTS : "has"
    ORGANIZATIONS ||--o{ EMPLOYEES : "has"
    ORGANIZATIONS ||--o{ ROLES : "has"
    ORGANIZATIONS ||--o{ PERMISSIONS : "has"
    ORGANIZATIONS ||--o{ HOLIDAYS : "has"
    ORGANIZATIONS ||--o{ SHIFTS : "has"

    LOCATIONS ||--o{ EMPLOYEES : "located_at"
    DEPARTMENTS ||--o{ EMPLOYEES : "belongs_to"
    DEPARTMENTS |o--|| EMPLOYEES : "managed_by"
    DESIGNATIONS ||--o{ EMPLOYEES : "assigned"
    SHIFTS ||--o{ EMPLOYEES : "assigned"

    EMPLOYEES ||--o{ ATTENDANCES : "records"
    EMPLOYEES ||--o{ LEAVES : "requests"
    EMPLOYEES ||--o{ NOTIFICATIONS : "receives"
    EMPLOYEES ||--o{ AUDIT_LOGS : "performs"
    EMPLOYEES }|--|{ ROLES : "employee_roles"
    ROLES }|--|{ PERMISSIONS : "role_permissions"

    ORGANIZATIONS {
        uuid id PK
        string name
        string subscription_plan
        boolean is_active
    }
    EMPLOYEES {
        uuid id PK
        uuid organization_id FK
        string email
        string password_hash
        string first_name
        string last_name
        uuid department_id FK
        uuid designation_id FK
        uuid location_id FK
        uuid shift_id FK
        uuid legal_entity_id FK
        string work_location
    }
    ATTENDANCES {
        uuid id PK
        uuid organization_id FK
        uuid employee_id FK
        date date
        datetime clock_in
        datetime clock_out
        string status
    }
    LEAVES {
        uuid id PK
        uuid organization_id FK
        uuid employee_id FK
        string leave_type
        date start_date
        date end_date
        string status
        uuid approved_by FK
    }
```

### Area B: Payroll & Compliance Pack Architecture

```mermaid
erDiagram
    HR_LEGAL_ENTITIES ||--o{ HR_EMPLOYEE_STATUTORY_IDS : "has"
    HR_COMPLIANCE_PACKS ||--o{ HR_PACK_STATUTORY_RULES : "contains"
    HR_COMPLIANCE_PACKS ||--o{ HR_PACK_LEAVE_TYPES : "defines"
    HR_COMPLIANCE_PACKS ||--o{ HR_PACK_FILING_TEMPLATES : "specifies"

    EMPLOYEES ||--o{ HR_SALARY_STRUCTURES : "has"
    EMPLOYEES ||--o{ HR_PAYSLIPS : "receives"
    EMPLOYEES ||--o{ HR_COMPENSATION_REVISIONS : "proposed"
    EMPLOYEES ||--o{ HR_GARNISHMENTS : "deducted"

    HR_PAYROLL_RUNS ||--o{ HR_PAYSLIPS : "generates"

    HR_LEGAL_ENTITIES {
        uuid id PK
        uuid organization_id FK
        string entity_name
        string country_code
        string state_province
    }
    HR_COMPLIANCE_PACKS {
        uuid id PK
        uuid organization_id FK
        string pack_name
        string country_code
        date effective_from
    }
    HR_SALARY_STRUCTURES {
        uuid id PK
        uuid organization_id FK
        uuid employee_id FK
        numeric basic_salary
        numeric hra
        numeric allowances
        boolean is_active
    }
    HR_PAYROLL_RUNS {
        uuid id PK
        uuid organization_id FK
        string pay_period
        date run_date
        string status
    }
    HR_PAYSLIPS {
        uuid id PK
        uuid payroll_run_id FK
        uuid employee_id FK
        numeric gross_pay
        numeric net_pay
        numeric pf_deduction
        numeric esi_deduction
        numeric tds_deduction
    }
```

### Area C: Talent Lifecycle, ATS & Performance (360)

```mermaid
erDiagram
    HR_JOB_REQUISITIONS ||--o{ HR_JOB_POSTINGS : "publishes"
    HR_JOB_POSTINGS ||--o{ HR_CANDIDATES : "receives"
    HR_PIPELINE_STAGES ||--o{ HR_CANDIDATES : "current_stage"
    HR_CANDIDATES ||--o{ HR_INTERVIEWS : "schedules"
    HR_INTERVIEWS ||--o{ HR_INTERVIEW_SCORECARDS : "rated"
    HR_CANDIDATES ||--o{ HR_OFFERS : "issued"

    HR_ONBOARDING_TEMPLATES ||--o{ HR_ONBOARDING_INSTANCES : "instantiates"
    HR_ONBOARDING_INSTANCES ||--o{ HR_ONBOARDING_INSTANCE_TASKS : "contains"
    HR_OFFBOARDING_TEMPLATES ||--o{ HR_OFFBOARDING_INSTANCES : "instantiates"
    HR_OFFBOARDING_INSTANCES ||--o{ HR_EXIT_INTERVIEWS : "concludes"

    HR_REVIEW_CYCLES ||--o{ HR_REVIEW_INSTANCES : "contains"
    HR_REVIEW_INSTANCES ||--o{ HR_REVIEW_RESPONSES : "collects"
    HR_GOALS ||--o{ HR_GOALS : "cascades_parent"
    HR_REVIEW_INSTANCES ||--o{ HR_PIPS : "triggers"

    HR_CANDIDATES {
        uuid id PK
        string first_name
        string last_name
        string email
        uuid current_stage_id FK
        string bgv_status
    }
    HR_REVIEW_CYCLES {
        uuid id PK
        string title
        date start_date
        date end_date
        string status
    }
```

### Area D: Risk, Health & Safety, Employee Relations & LOA

```mermaid
erDiagram
    EMPLOYEES ||--o{ HR_SAFETY_INCIDENTS : "reported"
    EMPLOYEES ||--o{ HR_OCCUPATIONAL_HEALTH_CASES : "subject"
    EMPLOYEES ||--o{ HR_REHAB_CASES : "rehab"
    HR_REHAB_CASES ||--o{ HR_RETURN_TO_WORK_PLANS : "structured"
    EMPLOYEES ||--o{ HR_EAP_REFERRALS : "referred"

    EMPLOYEES ||--o{ HR_GRIEVANCES : "filed"
    HR_GRIEVANCES ||--o| HR_ER_CASES : "escalated"
    HR_ER_CASES ||--o{ HR_INVESTIGATION_RECORDS : "logs"
    EMPLOYEES ||--o{ HR_DISCIPLINARY_ACTIONS : "actioned"
    EMPLOYEES ||--o{ HR_POSH_COMPLAINTS : "filed"

    EMPLOYEES ||--o{ HR_LOA_CASES : "requested"
    HR_LOA_CASES ||--o{ HR_LOA_DOCUMENTATION : "attaches"
    HR_LOA_CASES ||--o{ HR_LOA_EXTENSIONS : "extended"

    HR_SAFETY_INCIDENTS {
        uuid id PK
        uuid reported_by FK
        date incident_date
        string severity
    }
    HR_POSH_COMPLAINTS {
        uuid id PK
        uuid filed_by FK
        date incident_date
        date statutory_deadline
        string status
    }
    HR_LOA_CASES {
        uuid id PK
        uuid employee_id FK
        string loa_type
        date start_date
        date expected_end_date
    }
```

---

## 4. Functional Table Reference

Every database table in Eerly HR organized by functional domain:

### Domain 1: Core Organization & Authentication

- `organizations`: Root tenant entity (`subscription_plan`, `is_active`).
- `locations`: Physical/office branches (`organization_id`, `address`, `country_code`).
- `departments`: Functional departments (`manager_id` FK to `employees.id`).
- `designations`: Job titles (`organization_id`, `title`).
- `shifts`: Work shifts (`start_time`, `end_time`).
- `employees`: Core workforce records (`email`, `password_hash`, `legal_entity_id`, `work_location`).
- `roles`: Role definitions (`Administrator`, `Manager`, `Employee`, `Health & Safety Officer`, `Ethics/Compliance Officer`, `Recruiter`).
- `permissions`: Fine-grained permission strings (e.g. `employee:view_all`, `payroll:approve`).
- `role_permissions`: M2M join table linking roles to permissions.
- `employee_roles`: M2M join table linking employees to assigned roles.
- `user_sessions`: JWT refresh tokens and active user session tracking.
- `attendances`: Daily clock-in/out records (`clock_in`, `clock_out`, `status`).
- `holidays`: Location-specific holiday calendar (`location_id`, `date`).
- `leaves`: Leave applications (`leave_type`, `start_date`, `end_date`, `status`, `approved_by`).
- `assets`: Laptop/equipment allocation (`serial_number`, `assigned_to`).
- `notifications`: In-app notification queue (`employee_id`, `title`, `message`, `is_read`).
- `audit_logs`: Append-only audit trail (`actor_id`, `actor_type`, `action`, `entity_name`, `entity_id`, `old_values`, `new_values`).

### Domain 2: Compliance Pack & Payroll Statutory Engine

- `hr_legal_entities`: Statutory legal entities (`country_code`, `tax_registration_number`).
- `hr_employee_statutory_ids`: Sensitive, encrypted statutory IDs (`PAN`, `UAN`, `Aadhaar`, `SSN`).
- `hr_compliance_packs`: Swappable country statutory packs (`country_code`, `effective_from`).
- `hr_pack_statutory_rules`: Ruleset definitions (`EPF`, `ESI`, `TDS`, `PT`, `LWF`, `Bonus`).
- `hr_pack_leave_types`: Country-mandated leave minimums (`statutory_minimum`, `is_mandatory`).
- `hr_pack_filing_templates`: Statutory forms definitions (Form 24Q, ECR, Form 16).
- `hr_salary_structures`: Versioned employee salary components (`basic_salary`, `hra`, `allowances`).
- `hr_statutory_rules`: Global fallback statutory configuration keys.
- `hr_tax_slabs`: Progressive tax bracket tables.
- `hr_payroll_runs`: Batch monthly payroll run header (`pay_period`, `status`).
- `hr_payslips`: Individual payslip line calculations (`gross_pay`, `net_pay`, `pf`, `esi`, `tds`).
- `hr_compensation_revisions`: Forward-looking salary change proposals (`effective_date`, `status`).
- `hr_garnishments`: Court-ordered or loan salary deductions (`monthly_deduction`, `remaining_balance`).

### Domain 3: Recruiting & Applicant Tracking (ATS)

- `hr_job_requisitions`: Internal hiring approvals (`requested_by`, `headcount`, `status`).
- `hr_job_postings`: Public job postings (`job_requisition_id`, `title`, `status`).
- `hr_pipeline_stages`: Configurable ATS stages (`Applied`, `Screening`, `Interview`, `Offer`, `Hired`).
- `hr_candidates`: Candidate profiles (`email`, `current_stage_id`, `referrer_id`, `bgv_status`).
- `hr_candidate_stage_history`: Audit trail of candidate pipeline stage transitions.
- `hr_interviews`: Scheduled interview rounds (`interviewer_employee_id`, `scheduled_at`).
- `hr_interview_scorecards`: Independent scorecards (`recommendation`, `rating_json`).
- `hr_offers`: Employment offers (`proposed_salary_structure_id`, `start_date`, `status`).

### Domain 4: Onboarding & Offboarding

- `hr_onboarding_templates`: Reusable onboarding task templates.
- `hr_onboarding_template_tasks`: Individual template tasks.
- `hr_onboarding_instances`: Active new hire onboarding workflows (`employee_id`, `buddy_employee_id`).
- `hr_onboarding_instance_tasks`: Checklist items (`is_completed`, `completed_at`).
- `hr_offboarding_templates`: Reusable separation task templates.
- `hr_offboarding_template_tasks`: Individual offboarding template tasks.
- `hr_offboarding_instances`: Active separation clearance workflows (`employee_id`, `clearance_status`).
- `hr_offboarding_instance_tasks`: Separation clearance checklist items.
- `hr_exit_interviews`: Departure feedback records (`conducted_by_employee_id`, `feedback`).

### Domain 5: Performance Management & Goals (360 OKRs)

- `performances`: Legacy simple performance scores (`reviewer_id`, `score`, `status`).
- `hr_review_cycles`: Bounded evaluation periods (`start_date`, `end_date`, `status`).
- `hr_goals`: OKRs supporting parent cascading links (`parent_goal_id`, `weight`).
- `hr_feedback_entries`: Multi-scope continuous feedback (`visibility_scope`).
- `hr_review_instances`: Employee evaluation instance (`cycle_id`, `employee_id`, `status`).
- `hr_review_responses`: Questionnaires (`reviewer_employee_id`, `answers_json`).
- `hr_calibration_adjustments`: Post-cycle rating adjustment audit log.
- `hr_pips`: Performance Improvement Plans (`start_date`, `end_date`, `status`).
- `hr_pip_checkins`: Weekly/bi-weekly PIP progress check-in notes.

### Domain 6: Health, Safety & Rehabilitation (Strict RLS)

- `hr_safety_incidents`: Workplace accident logs (`reported_by`, `severity`, `location`).
- `hr_occupational_health_cases`: Medical case files (`diagnosis`, `medical_restrictions`).
- `hr_rehab_cases`: Vocational rehabilitation cases.
- `hr_return_to_work_plans`: Graduated return schedules (`rehab_case_id`, `modified_duties`).
- `hr_accommodation_requests`: Physical workspace accommodations (`workstation_modifications`).
- `hr_fitness_for_duty_certifications`: Medical clearance certificates (`certifying_physician`, `cleared_date`).
- `hr_workers_comp_claims`: Worker compensation claims (`claim_number`, `amount_claimed`).
- `hr_ergonomic_assessment_requests`: Workspace ergonomic evaluations.
- `hr_eap_referrals`: Employee Assistance Program referral tracking (**Strictly zero diagnostic notes**).

### Domain 7: Employee Relations & Compliance Calendar

- `hr_grievances`: Employee complaint intake (`filed_by`, `category`, `description`).
- `hr_er_cases`: Formal case files (`assigned_investigator_id`, `status`).
- `hr_disciplinary_actions`: Warnings or terminations (`pip_id`, `action_type`, `effective_date`).
- `hr_investigation_records`: Interview notes and findings (`case_id`, `note_type`).
- `hr_union_relations_records`: Works council / union meeting logs and agreements.
- `hr_whistleblower_reports`: Ethics hotline intake (`filer_employee_id` nullable for anonymity).
- `hr_compliance_obligations`: Recurring statutory deadlines (`country_code`, `next_due_date`).
- `hr_compliance_completions`: Audit evidence logs for completed obligations.
- `hr_eeo_privacy_requests`: GDPR / EEO subject data access or deletion requests.
- `hr_work_authorization_records`: Right-to-work visa / passport validation (`expiry_date`, `verification_status`).

### Domain 8: Documents, Expenses, Analytics & Extensions

- `documents`: Legacy simple document references (`file_path`, `file_type`).
- `hr_document_types`: Vault categories (`ID`, `Tax`, `Medical`, `Policy`).
- `hr_documents`: Vault document headers (`confidentiality_tier`, `owner_id`).
- `hr_document_versions`: Storage metadata (`storage_backend`, `storage_key`, `version`).
- `hr_document_expiry_alerts`: Scheduled expiration warning triggers.
- `hr_document_acknowledgments`: Employee policy read acknowledgments (`acknowledged_at`).
- `hr_document_access_logs`: Read access audit log for confidential vault documents.
- `hr_travel_requests`: Pre-approval travel requests (`destination`, `estimated_cost`).
- `hr_per_diem_policies`: Daily allowance policies by grade and tier.
- `hr_expense_claims`: Multi-item reimbursement claims (`total_amount`, `status`).
- `hr_expense_line_items`: Line item breakdown (`category`, `amount`, `receipt_document_id`).
- `hr_expense_policy_flags`: Automated policy violation warnings (`flag_type`, `severity`).
- `hr_corporate_card_transactions`: Credit card charge reconciliation (`transaction_date`, `matched_claim_id`).
- `hr_survey_definitions`: Pulse survey campaigns (`is_anonymous`, `questions_json`).
- `hr_survey_responses`: Survey responses (`employee_id` zeroed on anonymous surveys).
- `hr_kudos_records`: Peer recognition feed (`sender_id`, `receiver_id`, `message`).
- `hr_helpdesk_tickets`: IT/HR service desk requests (`category`, `status`, `escalated`).
- `hr_visa_records`: Expatriate visa tracking (`visa_type`, `expiry_date`).
- `hr_relocation_requests`: Employee mobility relocation claims (`origin`, `destination`).
- `hr_benefit_plans`: Health/life benefit options (`provider`, `coverage_details`).
- `hr_benefit_enrollments`: Dependent benefit choices (`benefit_plan_id`, `premium_deduction`).
- `hr_contingent_workers`: Contractor tracking (`vendor`, `contract_end_date`).
- `hr_statement_of_works`: Statement of Work contract documents.
- `hr_fleet_vehicles`: Company vehicle asset tracking (`license_plate`, `assigned_employee_id`).
- `hr_fleet_maintenance_records`: Servicing expense records.

### Domain 9: Talent Compliance, Skills & Scale Features

- `hr_posh_committee_members`: Presiding officers and external committee members.
- `hr_posh_complaints`: Sexual harassment complaints (90-day statutory inquiry deadline).
- `hr_posh_complaint_committee_members`: Assigned committee members per POSH complaint.
- `hr_posh_annual_trainings`: Compliance training completion logs.
- `hr_contract_labour_engagements`: CLRA contract labour threshold monitoring.
- `hr_dpdp_consent_records`: DPDP data processing consent logs (`purpose`, `withdrawn_at`).
- `hr_dpdp_breach_logs`: Regulatory breach notification logs.
- `hr_job_grades`: Job leveling hierarchy (`grade_level`, `salary_band_min`, `salary_band_max`).
- `hr_job_families`: Job categorization groupings.
- `hr_skills`: Shared skills taxonomy.
- `hr_designation_skills`: Required skills per designation.
- `hr_employee_skills`: Verified employee skill proficiencies.
- `hr_background_verification_checks`: Background check tracking (`check_type`, `status`).
- `hr_loa_cases`: Extended leave of absence cases (`loa_type`, `expected_end_date`).
- `hr_loa_documentation`: Medical certificates attached to LOA cases.
- `hr_loa_extensions`: LOA extension approval requests.
- `hr_custom_field_definitions`: User-defined entity field definitions.
- `hr_custom_field_values`: Field values linked to entity records.
- `hr_approval_chain_definitions`: Multi-step approval workflows by amount/module.
- `hr_integration_configs`: Webhook and third-party integration settings.
- `hr_salary_advance_requests`: Emergency salary advance requests.
- `hr_earned_wage_access_records`: Earned wage access withdrawals.
- `hr_employee_loans`: Company employee loan principal and repayment schedules.
- `hr_workforce_transfers`: Inter-departmental or inter-company workforce transfers.
- `hr_org_unit_changes`: Organizational restructuring history.
- `hr_alumni_records`: Offboarded employee re-engagement profiles.
- `hr_internal_opportunities`: Internal job marketplace postings.
- `hr_marketplace_matches`: AI skill-matched job suggestions.

### Domain 10: Position Management & Compensation Planning

- `hr_positions`: Budgeted position slots (`title`, `department_id`, `cost_center`, `budgeted_headcount`, `reports_to_position_id`, `status`, `is_critical`).
- `hr_position_assignments`: Occupancy tracking history (`position_id`, `employee_id`, `assigned_from`, `assigned_to`).
- `hr_comp_cycles`: Merit review cycle definitions (`cycle_name`, `period`, `status`, `effective_date`).
- `hr_comp_budget_pools`: Allocated budget pools by Organization/Department/JobGrade (`comp_cycle_id`, `total_budget_amount`, `allocated_amount`).
- `hr_merit_recommendations`: Manager salary increase submissions (`comp_cycle_id`, `budget_pool_id`, `employee_id`, `manager_id`, `recommended_increase_amount`, `status`).

### Domain 11: Succession Planning

- `hr_succession_pools`: Succession pools for critical positions (`position_id`, `last_reviewed_at`).
- `hr_successor_candidates`: Candidates in succession pools (`pool_id`, `employee_id`, `readiness_rating`, `potential_rating`, `development_plan_type`, `development_plan_reference_id`).
- `hr_succession_reviews`: Historical review events for succession pools (`pool_id`, `reviewed_by`, `reviewed_at`, `changes_summary`).

### Domain 12: People Analytics & DEI Reporting

- Operating as a pure aggregate query/reporting layer over Domains 1–11.
- **DEI Reporting Status**: Shell built (`/api/v1/analytics/dei`), demographic data-collection deliberately not implemented pending a governance and legal consent decision.

### Domain 13: LMS Depth & Certifications

- `hr_courses`: Structured courses (`title`, `description`, `category`, `is_mandatory`, `duration`, `delivery_mode`, `content_reference`, `skill_id`).
- `hr_course_enrollments`: Course assignments and completions (`employee_id`, `course_id`, `assigned_by`, `assigned_at`, `due_date`, `completed_at`, `status`).
- `hr_certifications`: Certification definitions (`certification_name`, `related_course_id`, `issuing_body`, `validity_period_months`).
- `hr_employee_certifications`: Employee certifications (`employee_id`, `certification_id`, `issued_at`, `expires_at`, `status`).

### Domain 14: Open Enrollment Benefits Engine

- `hr_benefit_life_events`: Qualifying life events (`employee_id`, `event_type`, `event_date`, `reported_at`, `special_window_end`, `status`).
- Extensions to `hr_benefit_plans` (`plan_year`) and `hr_benefit_enrollments` (`triggered_by`, expanded `status` state machine).

---

## 5. Migration History Summary

The schema evolved chronologically across 20 Alembic migrations in `database/migrations/versions/`:

1. `060b92436493_initial_schema.py`: Initial core HR tables (`organizations`, `locations`, `departments`, `designations`, `shifts`, `employees`, `roles`, `permissions`, `role_permissions`, `employee_roles`, `attendances`, `holidays`, `leaves`, `payrolls`, `trainings`, `training_enrollments`, `performances`, `assets`, `documents`, `audit_logs`, `notifications`).
2. `b7e4f9a21c03_add_audit_logs_actor_type.py`: Added `actor_type` column (`user` vs `system`) and made `actor_id` nullable in `audit_logs` to prevent foreign key violations during system background job execution.
3. `a7a028687702_create_document_management_tables.py`: Created secure document vault schema (`hr_document_types`, `hr_documents`, `hr_document_versions`, `hr_document_expiry_alerts`, `hr_document_acknowledgments`, `hr_document_access_logs`).
4. `f5c0f26f54d7_create_travel_expense_tables.py`: Created travel and expense schema (`hr_travel_requests`, `hr_per_diem_policies`, `hr_expense_claims`, `hr_expense_line_items`, `hr_expense_policy_flags`, `hr_corporate_card_transactions`).
5. `e54809414d11_create_payroll_tables.py`: Introduced deep payroll calculation engine (`hr_salary_structures`, `hr_statutory_rules`, `hr_tax_slabs`, `hr_payroll_runs`, `hr_payslips`, `hr_compensation_revisions`, `hr_garnishments`).
6. `8bb8b0239b91_create_recruiting_tables.py`: Added ATS recruiting pipeline (`hr_job_requisitions`, `hr_job_postings`, `hr_pipeline_stages`, `hr_candidates`, `hr_candidate_stage_history`, `hr_interviews`, `hr_interview_scorecards`, `hr_offers`).
7. `dc11c285f762_create_onboarding_offboarding_tables.py`: Added onboarding and offboarding templates and instance workflows (`hr_onboarding_templates`, `hr_onboarding_template_tasks`, `hr_onboarding_instances`, `hr_onboarding_instance_tasks`, `hr_offboarding_templates`, `hr_offboarding_template_tasks`, `hr_offboarding_instances`, `hr_offboarding_instance_tasks`, `hr_exit_interviews`).
8. `8774528613f5_create_goals_and_performance_review_.py`: Added 360 performance review cycles, OKRs, and PIPs (`hr_review_cycles`, `hr_goals`, `hr_feedback_entries`, `hr_review_instances`, `hr_review_responses`, `hr_calibration_adjustments`, `hr_pips`, `hr_pip_checkins`).
9. `ff70903b7c58_add_performance_status_column.py`: Added `status` column to legacy `performances` table for backwards compatibility with the review engine.
10. `b6fdb64c8f33_create_health_safety_tables.py`: Created Health & Safety module with strict access controls (`hr_safety_incidents`, `hr_occupational_health_cases`, `hr_rehab_cases`, `hr_return_to_work_plans`, `hr_accommodation_requests`, `hr_fitness_for_duty_certifications`, `hr_workers_comp_claims`, `hr_ergonomic_assessment_requests`, `hr_eap_referrals`).
11. `0b2d1b6a5e22_create_employee_relations_tables.py`: Created Employee Relations and Compliance Calendar (`hr_grievances`, `hr_er_cases`, `hr_disciplinary_actions`, `hr_investigation_records`, `hr_union_relations_records`, `hr_whistleblower_reports`, `hr_compliance_obligations`, `hr_compliance_completions`, `hr_eeo_privacy_requests`, `hr_work_authorization_records`).
12. `b4fe1fb91612_create_analytics_engagement_extensions_.py`: Added Surveys, Peer Kudos, Helpdesk, Mobility, Benefits, Fleet, and Contingent Workforce (`hr_survey_definitions`, `hr_survey_responses`, `hr_kudos_records`, `hr_helpdesk_tickets`, `hr_visa_records`, `hr_relocation_requests`, `hr_benefit_plans`, `hr_benefit_enrollments`, `hr_contingent_workers`, `hr_statement_of_works`, `hr_fleet_vehicles`, `hr_fleet_maintenance_records`).
13. `7c26b307e225_create_compliance_pack_tables.py`: Migrated statutory calculation parameters from loose global tables into the swappable Compliance Pack framework (`hr_legal_entities`, `hr_employee_statutory_ids`, `hr_compliance_packs`, `hr_pack_statutory_rules`, `hr_pack_leave_types`, `hr_pack_filing_templates`).
14. `15eb4f883ea3_create_talent_lifecycle_compliance_.py`: Added POSH committee/complaints, CLRA, DPDP consent, Skills taxonomy, and BGV checks (`hr_posh_committee_members`, `hr_posh_complaints`, `hr_posh_complaint_committee_members`, `hr_posh_annual_trainings`, `hr_contract_labour_engagements`, `hr_dpdp_consent_records`, `hr_dpdp_breach_logs`, `hr_job_grades`, `hr_job_families`, `hr_skills`, `hr_designation_skills`, `hr_employee_skills`, `hr_background_verification_checks`).
15. `82bd7d7d462f_create_loa_tables_and_extend_risk_.py`: Added Leave of Absence case management (`hr_loa_cases`, `hr_loa_documentation`, `hr_loa_extensions`) and linked PIP outcomes to disciplinary actions.
16. `27988cded383_create_admin_config_tables.py`: Added Admin custom fields, approval chains, and integration settings (`hr_custom_field_definitions`, `hr_custom_field_values`, `hr_approval_chain_definitions`, `hr_integration_configs`).
17. `3eb33c1407da_create_scale_features_tables.py`: Added Enterprise scale features (`hr_salary_advance_requests`, `hr_earned_wage_access_records`, `hr_employee_loans`, `hr_workforce_transfers`, `hr_org_unit_changes`, `hr_alumni_records`, `hr_internal_opportunities`, `hr_marketplace_matches`).
18. `4f910a552b81_create_position_and_compensation_planning_tables.py`: Added Position Management and Compensation Planning (`hr_positions`, `hr_position_assignments`, `hr_comp_cycles`, `hr_comp_budget_pools`, `hr_merit_recommendations`, and added `position_id` FK column to `hr_job_requisitions`).
19. `5a820b127394_create_succession_planning_tables.py`: Added Succession Planning (`hr_succession_pools`, `hr_successor_candidates`, `hr_succession_reviews`, and added `is_critical` column to `hr_positions`).
20. `6f830a129485_create_lms_and_open_enrollment_tables.py`: Added LMS Depth (`hr_courses`, `hr_course_enrollments`, `hr_certifications`, `hr_employee_certifications`) and Open Enrollment Benefits (`hr_benefit_life_events`, added `plan_year` to `hr_benefit_plans`, and added `triggered_by` to `hr_benefit_enrollments`).
