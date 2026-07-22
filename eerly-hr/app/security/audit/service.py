from uuid import UUID
from typing import Optional, Any
from sqlalchemy.orm import Session
from app.database.models.operation import AuditLog

# Sentinel UUID used by scheduler helpers; must never be persisted as actor_id.
ZERO_ACTOR_ID = UUID("00000000-0000-0000-0000-000000000000")


def _normalize_actor(actor_id: Optional[UUID]) -> Optional[UUID]:
    if actor_id == ZERO_ACTOR_ID:
        return None
    return actor_id


def _resolve_actor_type(actor_id: Optional[UUID], actor_type: Optional[str]) -> str:
    if actor_type is not None:
        return actor_type
    return "user" if actor_id is not None else "system"


def create_audit_entry(
    db: Session,
    organization_id: UUID,
    actor_id: Optional[UUID],
    action: str,
    entity_name: str,
    entity_id: UUID,
    old_values: Optional[dict] = None,
    new_values: Optional[dict] = None,
    ip_address: Optional[str] = None,
    actor_type: Optional[str] = None,
) -> AuditLog:
    """Creates and persists an append-only audit log entry in the database."""
    actor_id = _normalize_actor(actor_id)
    actor_type = _resolve_actor_type(actor_id, actor_type)

    audit = AuditLog(
        organization_id=organization_id,
        actor_id=actor_id,
        actor_type=actor_type,
        action=action,
        entity_name=entity_name,
        entity_id=entity_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=ip_address,
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)
    return audit


def log_security_check(
    db: Session,
    organization_id: UUID,
    actor_id: Optional[UUID],
    check_type: str,      # "PERMISSION" or "ENTITLEMENT"
    target: str,          # Name of the permission/entitlement checked
    result: str,          # "GRANTED" or "DENIED"
    ip_address: Optional[str] = None
) -> None:
    """Logs the details of a security authorization check or subscription check."""
    create_audit_entry(
        db=db,
        organization_id=organization_id,
        actor_id=actor_id,
        actor_type="system" if (actor_id is None or actor_id == ZERO_ACTOR_ID) else "user",
        action=f"{check_type}_CHECK_{result}",
        entity_name="SecurityGate",
        entity_id=actor_id if actor_id else organization_id,
        old_values=None,
        new_values={"target": target, "result": result},
        ip_address=ip_address,
    )
