from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID
from app.database.session.session import get_db
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.security.authorization.data_mask import mask_employee_sensitive_data, enforce_record_level_security
from app.security.rate_limit import RateLimitDependency, validate_api_key
from app.database.models.auth import Employee

router = APIRouter(prefix="/example", tags=["Example"])

# 1. Jointly applied RBAC + Entitlement gate endpoint
@router.post(
    "/payroll/process",
    dependencies=[
        Depends(RateLimitDependency(limit=5, window=60)),     # Rate limit: 5 req/min
        Depends(PermissionRequired("payroll:process")),       # RBAC check
        Depends(EntitlementRequired("payroll"))               # Subscription feature check
    ]
)
async def process_payroll(current_user: Employee = Depends(get_current_user)):
    """Processes payroll for the organization.
    Requires:
    - User has 'payroll:process' permission.
    - Organization is subscribed to a tier that includes the 'payroll' entitlement.
    """
    return {
        "status": "success",
        "message": "Payroll process triggered successfully.",
        "operator": current_user.email
    }


# 2. Machine-to-Machine endpoint secured via API Key
@router.get(
    "/m2m/sync", 
    dependencies=[Depends(validate_api_key)]
)
async def m2m_sync():
    """Endpoint for third-party machine clients (like Eerly Studio) 
    authenticated using API keys.
    """
    return {
        "status": "success",
        "message": "M2M integration authentication successful. Synchronization in progress."
    }


# 3. Field-Level & Record-Level Security endpoint
@router.get(
    "/employees/{employee_id}",
    dependencies=[Depends(RateLimitDependency(limit=30, window=60))]
)
async def get_employee_record(
    employee_id: str,
    current_user: Employee = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Fetches details of an employee.
    Enforces:
    - Record-level restriction: Manager can only read direct report profiles.
    - Field-level masking: Hides salary and financial details from unauthorized viewers.
    """
    try:
        emp_uuid = UUID(employee_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid UUID format."
        )

    # Fetch employee record
    employee = db.query(Employee).filter(
        Employee.id == emp_uuid,
        Employee.organization_id == current_user.organization_id,
        Employee.is_deleted == False
    ).first()

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found."
        )

    # Record-Level Security check (raises 403 if unauthorized)
    enforce_record_level_security(employee, current_user)

    # Mimic raw model data load containing sensitive fields
    employee_data = {
        "id": str(employee.id),
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "email": employee.email,
        "basic_salary": "8500.00",  # Sensitive field
        "bank_account": "GB12BARC20000012345678"  # Sensitive field
    }

    # Field-Level Security masking
    secured_payload = mask_employee_sensitive_data(employee_data, current_user)

    return secured_payload
