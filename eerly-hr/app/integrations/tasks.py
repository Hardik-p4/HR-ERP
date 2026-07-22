from uuid import UUID
from app.database.models.auth import Employee

# Hardcoded System identity for scheduler jobs
SYSTEM_ACTOR_ID = UUID("00000000-0000-0000-0000-000000000000")
SYSTEM_ORGANIZATION_ID = UUID("11111111-1111-1111-1111-111111111111")

def get_system_actor() -> Employee:
    """Helper to mock a system-level administrative actor for validations."""
    actor = Employee(
        id=SYSTEM_ACTOR_ID,
        organization_id=SYSTEM_ORGANIZATION_ID,
        email="system-scheduler@eerly.hr",
        password_hash="[SYSTEM]",
        first_name="System",
        last_name="Scheduler"
    )
    # Expose dummy role/permissions so validations do not fail
    from app.database.models.auth import Role, Permission
    role = Role(name="SystemAdmin", organization_id=SYSTEM_ORGANIZATION_ID)
    role.permissions = [
        Permission(name="attendance:create", organization_id=SYSTEM_ORGANIZATION_ID),
        Permission(name="leave:create", organization_id=SYSTEM_ORGANIZATION_ID),
        Permission(name="leave:approve", organization_id=SYSTEM_ORGANIZATION_ID),
        Permission(name="asset:update", organization_id=SYSTEM_ORGANIZATION_ID),
        Permission(name="performance:submit", organization_id=SYSTEM_ORGANIZATION_ID),
        Permission(name="employee:create", organization_id=SYSTEM_ORGANIZATION_ID)
    ]
    actor.roles = [role]
    return actor
