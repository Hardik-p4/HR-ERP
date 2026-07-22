-- Clear all tables
TRUNCATE TABLE organizations, employees, roles, permissions, locations, departments, designations, shifts, holidays, attendances, leaves, payrolls, trainings, training_enrollments, performances, assets, documents, audit_logs, notifications CASCADE;

-- Insert Organization A
INSERT INTO organizations (id, name, subscription_plan, is_active, version, is_deleted, created_at, updated_at) 
VALUES ('11111111-1111-1111-1111-11111111111a', 'Organization A', 'Enterprise', true, 1, false, NOW(), NOW());

-- Insert Organization B
INSERT INTO organizations (id, name, subscription_plan, is_active, version, is_deleted, created_at, updated_at) 
VALUES ('22222222-2222-2222-2222-22222222222b', 'Organization B', 'Enterprise', true, 1, false, NOW(), NOW());

-- Seed Role & Permissions for Org A (Administrator)
INSERT INTO roles (id, name, organization_id, version, is_deleted, created_at, updated_at)
VALUES ('11111111-1111-1111-1111-111111111110', 'Administrator', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW());

INSERT INTO permissions (id, name, organization_id, version, is_deleted, created_at, updated_at)
VALUES 
('11111111-1111-1111-1111-111111111a01', 'employee:create', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a02', 'employee:read', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a03', 'employee:list', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a04', 'employee:view_sensitive', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a05', 'employee:view_all', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a06', 'department:create', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a07', 'department:read', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a08', 'department:list', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a09', 'location:create', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a10', 'location:read', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW()),
('11111111-1111-1111-1111-111111111a11', 'location:list', '11111111-1111-1111-1111-11111111111a', 1, false, NOW(), NOW());

INSERT INTO role_permissions (role_id, permission_id, organization_id)
SELECT '11111111-1111-1111-1111-111111111110', id, '11111111-1111-1111-1111-11111111111a' FROM permissions WHERE organization_id = '11111111-1111-1111-1111-11111111111a';


-- Seed Role & Permissions for Org B (Administrator)
INSERT INTO roles (id, name, organization_id, version, is_deleted, created_at, updated_at)
VALUES ('22222222-2222-2222-2222-222222222220', 'Administrator', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW());

INSERT INTO permissions (id, name, organization_id, version, is_deleted, created_at, updated_at)
VALUES 
('22222222-2222-2222-2222-222222222b01', 'employee:create', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b02', 'employee:read', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b03', 'employee:list', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b04', 'employee:view_sensitive', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b05', 'employee:view_all', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b06', 'department:create', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b07', 'department:read', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b08', 'department:list', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b09', 'location:create', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b10', 'location:read', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW()),
('22222222-2222-2222-2222-222222222b11', 'location:list', '22222222-2222-2222-2222-22222222222b', 1, false, NOW(), NOW());

INSERT INTO role_permissions (role_id, permission_id, organization_id)
SELECT '22222222-2222-2222-2222-222222222220', id, '22222222-2222-2222-2222-22222222222b' FROM permissions WHERE organization_id = '22222222-2222-2222-2222-22222222222b';


-- Seed Employees for Org A
-- Admin A
INSERT INTO employees (id, organization_id, email, password_hash, first_name, last_name, is_active, version, is_deleted, created_at, updated_at)
VALUES ('11111111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-11111111111a', 'admin_a@eerly.hr', '$2b$12$QCUGtW/HdfaPHWKDE0hr/e//4MXSWbRjbT8q/dXCsattB6r2l4whC', 'Admin', 'A', true, 1, false, NOW(), NOW());

INSERT INTO employee_roles (employee_id, role_id, organization_id)
VALUES ('11111111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111110', '11111111-1111-1111-1111-11111111111a');

-- User A (Standard Employee, no roles assigned)
INSERT INTO employees (id, organization_id, email, password_hash, first_name, last_name, is_active, version, is_deleted, created_at, updated_at)
VALUES ('11111111-1111-1111-1111-111111111112', '11111111-1111-1111-1111-11111111111a', 'user_a@eerly.hr', '$2b$12$kkIoKagD0B8bfUMyOmAhnOV2d1SiI/VwoANwJ7GnSWLwsISbuIeoS', 'User', 'A', true, 1, false, NOW(), NOW());


-- Seed Employees for Org B
-- Admin B
INSERT INTO employees (id, organization_id, email, password_hash, first_name, last_name, is_active, version, is_deleted, created_at, updated_at)
VALUES ('22222222-2222-2222-2222-222222222221', '22222222-2222-2222-2222-22222222222b', 'admin_b@eerly.hr', '$2b$12$QCUGtW/HdfaPHWKDE0hr/e//4MXSWbRjbT8q/dXCsattB6r2l4whC', 'Admin', 'B', true, 1, false, NOW(), NOW());

INSERT INTO employee_roles (employee_id, role_id, organization_id)
VALUES ('22222222-2222-2222-2222-222222222221', '22222222-2222-2222-2222-222222222220', '22222222-2222-2222-2222-22222222222b');

-- User B (Standard Employee, no roles assigned)
INSERT INTO employees (id, organization_id, email, password_hash, first_name, last_name, is_active, version, is_deleted, created_at, updated_at)
VALUES ('22222222-2222-2222-2222-222222222222', '22222222-2222-2222-2222-22222222222b', 'user_b@eerly.hr', '$2b$12$kkIoKagD0B8bfUMyOmAhnOV2d1SiI/VwoANwJ7GnSWLwsISbuIeoS', 'User', 'B', true, 1, false, NOW(), NOW());
