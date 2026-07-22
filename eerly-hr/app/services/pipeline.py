from typing import Callable, Any, Dict, Optional
from sqlalchemy.orm import Session
from uuid import UUID
import logging
from app.security.audit.service import create_audit_entry, ZERO_ACTOR_ID
from app.services.events.dispatcher import dispatcher
from app.database.models.auth import Employee
from app.database.models.operation import Notification
from app.domain.entities.exceptions import PermissionDeniedException, EntitlementException

logger = logging.getLogger(__name__)

def execute_write_pipeline(
    db: Session,
    actor: Employee,
    input_validation_fn: Callable[[], None],
    business_validation_fn: Callable[[], None],
    duplicate_detection_fn: Callable[[], None],
    permission_name: str,
    entitlement_name: str,
    approval_validation_fn: Optional[Callable[[], None]],
    repository_transaction_fn: Callable[[], Any],
    audit_action: str,
    audit_entity_name: str,
    domain_event_fn: Callable[[Any], Any],
    notification_title: Optional[str] = None,
    notification_message_fn: Optional[Callable[[Any], str]] = None,
    notification_employee_id_fn: Optional[Callable[[Any], UUID]] = None
) -> Any:
    """Executes the exact 11-step write pipeline for operations, rolling back transactions on any error.
    
    Pipeline Steps:
    1. Input Validation
    2. Business Validation
    3. Duplicate Detection
    4. Permission Validation
    5. Entitlement Validation
    6. Approval Validation
    7. Audit Creation
    8. Repository Transaction
    9. Commit
    10. Domain Event Publication
    11. Notification Dispatched
    """
    if not actor.organization_id:
        raise ValueError("Actor must belong to an organization")

    # 1. Input Validation
    input_validation_fn()

    # 2. Business Validation
    business_validation_fn()

    # 3. Duplicate Detection
    duplicate_detection_fn()

    # 4. Permission Validation
    if not actor.has_permission(permission_name):
        raise PermissionDeniedException(f"Permission denied: Requires '{permission_name}'")

    # 5. Entitlement Validation
    from app.permissions.plan_config import PLAN_FEATURES
    from app.database.models.organization import Organization
    org = db.query(Organization).filter(Organization.id == actor.organization_id).first()
    plan_name = org.subscription_plan if org else "Starter"
    if entitlement_name not in PLAN_FEATURES.get(plan_name, []):
        raise EntitlementException(f"Entitlement denied: Feature '{entitlement_name}' is not enabled on subscription '{plan_name}'")

    # 6. Approval Validation
    if approval_validation_fn:
        approval_validation_fn()

    # 8. Repository Transaction (starts savepoint / nested transaction)
    db.begin_nested()
    try:
        result = repository_transaction_fn()
        db.flush()

        # 7. Audit Creation (Append-only)
        create_audit_entry(
            db=db,
            organization_id=actor.organization_id,
            actor_id=actor.id,
            actor_type="system" if actor.id == ZERO_ACTOR_ID else "user",
            action=audit_action,
            entity_name=audit_entity_name,
            entity_id=result.id if hasattr(result, "id") else actor.id,
            new_values={"status": "committed"},
        )

        # 9. Commit
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Write pipeline transaction failed and was rolled back: {e}")
        raise e

    # 10. Domain Event
    event = domain_event_fn(result)
    if event:
        dispatcher.dispatch(event)

    # 11. Notification
    if notification_title and notification_message_fn and notification_employee_id_fn:
        target_employee_id = notification_employee_id_fn(result)
        message_content = notification_message_fn(result)
        
        notification = Notification(
            organization_id=actor.organization_id,
            employee_id=target_employee_id,
            title=notification_title,
            message=message_content
        )
        db.add(notification)
        db.commit()

    return result
