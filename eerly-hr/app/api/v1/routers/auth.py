from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, Optional
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.services.stubs import (
    employee_service,
    role_service,
    permission_service
)
from app.security.authentication.jwt import create_access_token, create_refresh_token
from app.security.authentication.hash import verify_password

from pydantic import BaseModel
from app.security.rate_limit import RateLimitDependency
from sqlalchemy.orm import Session
from app.database.session.session import get_db

router = APIRouter(tags=["Auth & Identity Management"])

class OrganizationRegisterPayload(BaseModel):
    organization_name: str
    subscription_plan: Optional[str] = "Enterprise"
    admin_email: str
    admin_password: str
    admin_first_name: str
    admin_last_name: str

@router.post(
    "/auth/register-organization",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RateLimitDependency(limit=5, window=900))]
)
async def register_organization(
    payload: OrganizationRegisterPayload,
    db: Session = Depends(get_db)
):
    """Public self-service endpoint allowing a new tenant to register an Organization
    and initial Administrator user in a single request.
    """
    if len(payload.admin_password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters long")
    if not payload.organization_name.strip():
        raise HTTPException(status_code=400, detail="Organization name is required")

    from app.database.models.organization import Organization
    from app.database.models.auth import Role, Permission, role_permissions, employee_roles
    from app.security.authentication.hash import hash_password

    # Check duplicate email
    existing_emp = db.query(Employee).filter(
        Employee.email == payload.admin_email,
        Employee.is_deleted == False
    ).first()
    if existing_emp:
        raise HTTPException(status_code=409, detail=f"An employee with email '{payload.admin_email}' already exists.")

    # Check duplicate organization name
    existing_org = db.query(Organization).filter(
        Organization.name == payload.organization_name.strip(),
        Organization.is_deleted == False
    ).first()
    if existing_org:
        raise HTTPException(status_code=409, detail=f"An organization named '{payload.organization_name.strip()}' already exists.")

    db.begin_nested()
    try:
        org = Organization(
            name=payload.organization_name.strip(),
            subscription_plan=payload.subscription_plan or "Enterprise",
            is_active=True
        )
        db.add(org)
        db.flush()

        default_perms = [
            "employee:create", "employee:read", "employee:list", "employee:view_sensitive", "employee:view_all", "employee:view_reports",
            "org:read", "org:list",
            "location:create", "location:read", "location:list",
            "department:create", "department:read", "department:list",
            "designation:create", "designation:read", "designation:list",
            "shift:create", "shift:read", "shift:list",
            "holiday:create", "holiday:read", "holiday:list",
            "role:create", "role:read", "role:list",
            "permission:create", "permission:read", "permission:list",
            "attendance:create", "attendance:read", "attendance:list",
            "leave:create", "leave:read", "leave:list", "leave:approve",
            "payroll:create", "payroll:read", "payroll:list", "payroll:process", "payroll:approve",
            "asset:create", "asset:read", "asset:list",
            "document:create", "document:read", "document:list",
            "audit:read", "audit:list",
            "notification:create", "notification:read", "notification:list", "notification:update",
            "training:create", "training:read", "training:list", "training:enroll", "training:read_enrollment", "training:list_enrollments",
            "performance:create", "performance:read", "performance:list",
            "compliance:read", "compliance:list"
        ]

        perm_objs = []
        for p_name in default_perms:
            p = Permission(organization_id=org.id, name=p_name)
            db.add(p)
            perm_objs.append(p)
        db.flush()

        admin_role = Role(organization_id=org.id, name="Administrator")
        db.add(admin_role)
        db.flush()

        for p in perm_objs:
            db.execute(
                role_permissions.insert().values(
                    role_id=admin_role.id,
                    permission_id=p.id,
                    organization_id=org.id
                )
            )

        admin_emp = Employee(
            organization_id=org.id,
            email=payload.admin_email,
            password_hash=hash_password(payload.admin_password),
            first_name=payload.admin_first_name,
            last_name=payload.admin_last_name,
            is_active=True
        )
        db.add(admin_emp)
        db.flush()

        db.execute(
            employee_roles.insert().values(
                employee_id=admin_emp.id,
                role_id=admin_role.id,
                organization_id=org.id
            )
        )
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to register organization: {e}")

    access_token = create_access_token(data={"sub": str(admin_emp.id), "org_id": str(org.id)})
    refresh_token = create_refresh_token(data={"sub": str(admin_emp.id), "org_id": str(org.id)})

    return {
        "message": f"Organization '{org.name}' and administrator user '{admin_emp.email}' registered successfully.",
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "organization_id": str(org.id),
        "organization_name": org.name,
        "admin_employee_id": str(admin_emp.id),
        "admin_email": admin_emp.email
    }

# ----------------- LOGIN / AUTHENTICATION -----------------
from sqlalchemy.orm import Session
from app.database.session.session import get_db
from fastapi import Request, Form
from typing import Optional

@router.post("/auth/login", status_code=status.HTTP_200_OK)
async def login(
    request: Request,
    db: Session = Depends(get_db),
    username: Optional[str] = Form(None),
    password: Optional[str] = Form(None)
):
    """Standard user authentication endpoint with database verification and auto-bootstrapping."""
    email = username
    password_val = password
    
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            payload = await request.json()
            email = payload.get("email")
            password_val = payload.get("password")
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")
            
    if not email or not password_val:
        raise HTTPException(status_code=400, detail="Email and password are required")
        
    from app.security.authentication.hash import hash_password
    
    # Auto-bootstrap organization & admin user if database is completely empty
    emp_count = db.query(Employee).count()
    if emp_count == 0:
        db.begin_nested()
        try:
            from app.database.models.organization import Organization
            from app.database.models.auth import Role, Permission
            
            org = Organization(
                name="Eerly Org",
                subscription_plan="Enterprise",
                is_active=True
            )
            db.add(org)
            db.flush()
            
            perms = [
                "employee:create", "employee:read", "employee:list", "employee:view_sensitive", "employee:view_all", "employee:view_reports",
                "location:create", "location:read", "location:list",
                "department:create", "department:read", "department:list",
                "designation:create", "designation:read", "designation:list",
                "shift:create", "shift:read", "shift:list",
                "holiday:create", "holiday:read", "holiday:list",
                "role:create", "role:read", "role:list",
                "permission:create", "permission:read", "permission:list",
                "attendance:create", "attendance:read", "attendance:list",
                "leave:create", "leave:read", "leave:list",
                "payroll:create", "payroll:read", "payroll:list", "payroll:process",
                "asset:create", "asset:read", "asset:list",
                "document:create", "document:read", "document:list",
                "audit:read", "audit:list",
                "notification:create", "notification:read", "notification:list", "notification:update",
                "training:create", "training:read", "training:list", "training:enroll", "training:read_enrollment", "training:list_enrollments",
                "performance:create", "performance:read", "performance:list"
            ]
            perm_objs = []
            for p_name in perms:
                p = Permission(organization_id=org.id, name=p_name)
                db.add(p)
                perm_objs.append(p)
            db.flush()
            
            admin_role = Role(organization_id=org.id, name="Administrator")
            db.add(admin_role)
            db.flush()
            
            from app.database.models.auth import role_permissions
            for p in perm_objs:
                db.execute(
                    role_permissions.insert().values(
                        role_id=admin_role.id,
                        permission_id=p.id,
                        organization_id=org.id
                    )
                )
            
            admin_emp = Employee(
                organization_id=org.id,
                email="admin@eerly.hr",
                password_hash=hash_password("admin_password"),
                first_name="Admin",
                last_name="User",
                is_active=True
            )
            db.add(admin_emp)
            db.flush()
            
            from app.database.models.auth import employee_roles
            db.execute(
                employee_roles.insert().values(
                    employee_id=admin_emp.id,
                    role_id=admin_role.id,
                    organization_id=org.id
                )
            )
            db.commit()
        except Exception as e:
            db.rollback()
            raise HTTPException(status_code=500, detail=f"Failed to bootstrap: {e}")
            
    # Verify employee credentials against database
    employee = db.query(Employee).filter(
        Employee.email == email,
        Employee.is_deleted == False
    ).first()
    
    if not employee or not verify_password(password_val, employee.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
        
    access_token = create_access_token(data={"sub": str(employee.id), "org_id": str(employee.organization_id)})
    refresh_token = create_refresh_token(data={"sub": str(employee.id), "org_id": str(employee.organization_id)})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


# ----------------- EMPLOYEES -----------------
@router.post("/employees", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("employee:create")), Depends(EntitlementRequired("basic_hr"))])
async def create_employee(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return employee_service.create(current_user.organization_id, data, current_user.id)

@router.get("/employees/{emp_id}", dependencies=[Depends(PermissionRequired("employee:read")), Depends(EntitlementRequired("basic_hr"))])
async def get_employee(emp_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = employee_service.get_by_id(emp_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    return res

@router.get("/employees", dependencies=[Depends(PermissionRequired("employee:list")), Depends(EntitlementRequired("basic_hr"))])
async def list_employees(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return employee_service.list(current_user.organization_id, query)


# ----------------- ROLES (Gated to Pro+ via 'custom_roles' entitlement) -----------------
@router.post("/roles", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("role:create")), Depends(EntitlementRequired("custom_roles"))])
async def create_role(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return role_service.create(current_user.organization_id, data, current_user.id)

@router.get("/roles/{role_id}", dependencies=[Depends(PermissionRequired("role:read")), Depends(EntitlementRequired("custom_roles"))])
async def get_role(role_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = role_service.get_by_id(role_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    return res

@router.get("/roles", dependencies=[Depends(PermissionRequired("role:list")), Depends(EntitlementRequired("custom_roles"))])
async def list_roles(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return role_service.list(current_user.organization_id, query)


# ----------------- PERMISSIONS (Gated to Pro+ via 'custom_roles' entitlement) -----------------
@router.post("/permissions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("permission:create")), Depends(EntitlementRequired("custom_roles"))])
async def create_permission(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    return permission_service.create(current_user.organization_id, data, current_user.id)

@router.get("/permissions/{perm_id}", dependencies=[Depends(PermissionRequired("permission:read")), Depends(EntitlementRequired("custom_roles"))])
async def get_permission(perm_id: UUID, current_user: Employee = Depends(get_current_user)):
    res = permission_service.get_by_id(perm_id, current_user.organization_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permission not found")
    return res

@router.get("/permissions", dependencies=[Depends(PermissionRequired("permission:list")), Depends(EntitlementRequired("custom_roles"))])
async def list_permissions(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    return permission_service.list(current_user.organization_id, query)
