from uuid import UUID
from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from app.database.session.session import get_db
from app.security.authentication.oauth2 import oauth2_scheme
from app.security.authentication.jwt import decode_token
from app.database.models.auth import Employee
from app.security.audit.service import log_security_check

async def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> Employee:
    """Decodes the JWT access token and retrieves the current logged-in employee."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not token:
        raise credentials_exception

    payload = decode_token(token)
    if payload is None:
        raise credentials_exception

    user_id_str: str = payload.get("sub")
    org_id_str: str = payload.get("org_id")
    if user_id_str is None or org_id_str is None:
        raise credentials_exception
    
    try:
        user_id = UUID(user_id_str)
        org_id = UUID(org_id_str)
    except ValueError:
        raise credentials_exception

    # Query Employee with preloaded roles and permissions to prevent lazy-load issues
    employee = db.query(Employee).filter(
        Employee.id == user_id,
        Employee.organization_id == org_id,
        Employee.is_deleted == False
    ).first()

    if employee is None:
        raise credentials_exception
    
    from app.security.context import current_user_ctx
    current_user_ctx.set(employee)
    
    return employee


class PermissionRequired:
    """FastAPI dependency to enforce RBAC permissions. Audits every check."""
    def __init__(self, permission_name: str):
        self.permission_name = permission_name

    async def __call__(self, request: Request, current_user: Employee = Depends(get_current_user), db: Session = Depends(get_db)) -> Employee:
        client_ip = request.client.host if request.client else "unknown"
        
        if current_user.has_permission(self.permission_name):
            log_security_check(
                db=db,
                organization_id=current_user.organization_id,
                actor_id=current_user.id,
                check_type="PERMISSION",
                target=self.permission_name,
                result="GRANTED",
                ip_address=client_ip
            )
            return current_user
        
        # Log failure
        log_security_check(
            db=db,
            organization_id=current_user.organization_id,
            actor_id=current_user.id,
            check_type="PERMISSION",
            target=self.permission_name,
            result="DENIED",
            ip_address=client_ip
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: Requires permission '{self.permission_name}'"
        )
