from fastapi import HTTPException, status
from app.database.models.auth import Employee
from typing import Dict, Any, List

def mask_employee_sensitive_data(employee_payload: Dict[str, Any], current_user: Employee) -> Dict[str, Any]:
    """Field-Level Security: Removes sensitive fields (e.g., salary, bank accounts) 
    from the dictionary payload if the current user lacks the required permission.
    """
    sensitive_keys = ["basic_salary", "allowances", "deductions", "net_salary", "bank_account", "password_hash"]
    
    # Check if user has permission to view sensitive fields
    if current_user.has_permission("employee:view_sensitive"):
        return employee_payload
        
    # Mask or remove sensitive data
    masked_payload = employee_payload.copy()
    for key in sensitive_keys:
        if key in masked_payload:
            masked_payload[key] = "[MASKED / HIDDEN]"
            
    return masked_payload


def enforce_record_level_security(target_employee: Employee, current_user: Employee) -> None:
    """Record-Level Security: Restricts access to employee records.
    - An employee can view their own record.
    - A manager can view records of employees in departments they manage.
    - Users with the "employee:view_all" permission can view any record.
    """
    # 1. User can view themselves
    if target_employee.id == current_user.id:
        return

    # 2. Users with global view permission can access
    if current_user.has_permission("employee:view_all"):
        return

    # 3. Managers can view their department's employees
    if current_user.has_permission("employee:view_reports"):
        if target_employee.department and target_employee.department.manager_id == current_user.id:
            return

    # Deny access if no conditions match
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access Denied: You do not have permission to access this employee record."
    )
