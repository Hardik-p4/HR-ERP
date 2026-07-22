# Eerly HR ERP Entity-Relationship Diagram

This document contains a visual representation of the Eerly HR database schema showing all 18 models, their primary keys, foreign keys, and relationships.

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ LOCATIONS : "has"
    ORGANIZATIONS ||--o{ DEPARTMENTS : "has"
    ORGANIZATIONS ||--o{ EMPLOYEES : "has"
    ORGANIZATIONS ||--o{ ROLES : "has"
    ORGANIZATIONS ||--o{ PERMISSIONS : "has"
    ORGANIZATIONS ||--o{ HOLIDAYS : "has"

    LOCATIONS ||--o{ EMPLOYEES : "has"
    LOCATIONS ||--o{ HOLIDAYS : "applies_to"

    DEPARTMENTS ||--o{ EMPLOYEES : "has"
    DEPARTMENTS |o--|| EMPLOYEES : "managed_by"

    DESIGNATIONS ||--o{ EMPLOYEES : "assigned_to"

    SHIFTS ||--o{ EMPLOYEES : "has"

    EMPLOYEES ||--o{ ATTENDANCES : "records"
    EMPLOYEES ||--o{ LEAVES : "requests"
    EMPLOYEES ||--o{ LEAVES : "approves"
    EMPLOYEES ||--o{ PAYROLLS : "receives"
    EMPLOYEES ||--o{ TRAINING_ENROLLMENTS : "enrolled_in"
    EMPLOYEES ||--o{ PERFORMANCES : "reviewed"
    EMPLOYEES ||--o{ PERFORMANCES : "reviews"
    EMPLOYEES ||--o{ ASSETS : "assigned"
    EMPLOYEES ||--o{ DOCUMENTS : "owns"
    EMPLOYEES ||--o{ NOTIFICATIONS : "receives"
    EMPLOYEES ||--o{ AUDIT_LOGS : "performs"

    TRAININGS ||--o{ TRAINING_ENROLLMENTS : "has"

    EMPLOYEES }|--|{ ROLES : "employee_roles"
    ROLES }|--|{ PERMISSIONS : "role_permissions"

    ORGANIZATIONS {
        uuid id PK
        string name
        boolean is_active
    }

    LOCATIONS {
        uuid id PK
        uuid organization_id FK
        string name
        string address
    }

    DEPARTMENTS {
        uuid id PK
        uuid organization_id FK
        string name
        uuid manager_id FK
    }

    DESIGNATIONS {
        uuid id PK
        uuid organization_id FK
        string name
    }

    SHIFTS {
        uuid id PK
        uuid organization_id FK
        string name
        time start_time
        time end_time
    }

    EMPLOYEES {
        uuid id PK
        uuid organization_id FK
        string email
        string password_hash
        string first_name
        string last_name
        boolean is_active
        uuid department_id FK
        uuid designation_id FK
        uuid location_id FK
        uuid shift_id FK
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

    HOLIDAYS {
        uuid id PK
        uuid organization_id FK
        string name
        date date
        uuid location_id FK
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

    PAYROLLS {
        uuid id PK
        uuid organization_id FK
        uuid employee_id FK
        date pay_period_start
        date pay_period_end
        numeric basic_salary
        numeric allowances
        numeric deductions
        numeric net_salary
        string status
    }

    TRAININGS {
        uuid id PK
        uuid organization_id FK
        string name
        string description
        date start_date
        date end_date
    }

    TRAINING_ENROLLMENTS {
        uuid id PK
        uuid organization_id FK
        uuid employee_id FK
        uuid training_id FK
        string status
        datetime completed_at
    }

    PERFORMANCES {
        uuid id PK
        uuid organization_id FK
        uuid employee_id FK
        uuid reviewer_id FK
        date review_date
        numeric score
        string comments
    }

    ASSETS {
        uuid id PK
        uuid organization_id FK
        string name
        string serial_number
        string type
        uuid assigned_to FK
        date assigned_date
    }

    DOCUMENTS {
        uuid id PK
        uuid organization_id FK
        string name
        string file_path
        string file_type
        uuid employee_id FK
    }

    AUDIT_LOGS {
        uuid id PK
        uuid organization_id FK
        uuid actor_id FK
        string action
        string entity_name
        uuid entity_id
        json old_values
        json new_values
        string ip_address
    }

    NOTIFICATIONS {
        uuid id PK
        uuid organization_id FK
        uuid employee_id FK
        string title
        string message
        boolean is_read
        datetime read_at
    }
```
