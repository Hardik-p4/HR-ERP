from uuid import UUID
from typing import Optional
from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from app.database.session.session import get_db
from app.security.authorization.rbac import get_current_user
from app.database.models.auth import Employee
from app.database.models.organization import Organization
from app.permissions.plan_config import PLAN_FEATURES
from app.security.rate_limit import REDIS_AVAILABLE, r_client
from app.security.audit.service import log_security_check
import logging

logger = logging.getLogger(__name__)

def get_cached_plan(org_id: UUID) -> Optional[str]:
    """Retrieves cached subscription plan from Redis."""
    if REDIS_AVAILABLE and r_client is not None:
        try:
            return r_client.get(f"entitlement:{org_id}")
        except Exception as e:
            logger.error(f"Redis cache read error: {e}")
    return None

def set_cached_plan(org_id: UUID, plan_name: str) -> None:
    """Caches the organization's plan name in Redis."""
    if REDIS_AVAILABLE and r_client is not None:
        try:
            r_client.setex(f"entitlement:{org_id}", 86400, plan_name)  # Cache for 24 hours
        except Exception as e:
            logger.error(f"Redis cache write error: {e}")

def invalidate_entitlement_cache(org_id: UUID) -> None:
    """Invalidates the cached plan for the organization."""
    if REDIS_AVAILABLE and r_client is not None:
        try:
            r_client.delete(f"entitlement:{org_id}")
        except Exception as e:
            logger.error(f"Redis cache invalidation error: {e}")


class EntitlementRequired:
    """FastAPI dependency to enforce subscription entitlement checks.
    Raises structured 402 Payment Required errors on failure.
    Audits all check outcomes.
    """
    def __init__(self, feature_name: str):
        self.feature_name = feature_name

    async def __call__(
        self, 
        request: Request, 
        current_user: Employee = Depends(get_current_user), 
        db: Session = Depends(get_db)
    ) -> Employee:
        org_id = current_user.organization_id
        client_ip = request.client.host if request.client else "unknown"
        
        # 1. Check Redis Cache first
        plan_name = get_cached_plan(org_id) if org_id else None
        
        # 2. Cache miss: query database
        if not plan_name:
            org = db.query(Organization).filter(Organization.id == org_id).first()
            if not org:
                # Log denial
                log_security_check(
                    db=db,
                    organization_id=org_id if org_id else UUID(int=0),
                    actor_id=current_user.id,
                    check_type="ENTITLEMENT",
                    target=self.feature_name,
                    result="DENIED",
                    ip_address=client_ip
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Organization not found"
                )
            plan_name = org.subscription_plan
            if org_id:
                set_cached_plan(org_id, plan_name)

        # 3. Verify entitlement
        allowed_features = PLAN_FEATURES.get(plan_name, [])
        if self.feature_name in allowed_features:
            # Log success
            log_security_check(
                db=db,
                organization_id=org_id,
                actor_id=current_user.id,
                check_type="ENTITLEMENT",
                target=self.feature_name,
                result="GRANTED",
                ip_address=client_ip
            )
            return current_user
            
        # Log failure
        log_security_check(
            db=db,
            organization_id=org_id,
            actor_id=current_user.id,
            check_type="ENTITLEMENT",
            target=self.feature_name,
            result="DENIED",
            ip_address=client_ip
        )
        
        # Return structured upgrade requirement payload
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "error": "SubscriptionPlanEntitlementDenied",
                "message": f"Feature '{self.feature_name}' is not enabled on your current subscription plan.",
                "current_plan": plan_name,
                "required_action": "Upgrade subscription to access this feature."
            }
        )
