from uuid import UUID
from typing import Optional
from sqlalchemy.orm import Session
from app.database.models.auth import Employee, Role, Permission
from app.database.repositories.base import BaseRepository

class EmployeeRepository(BaseRepository[Employee]):
    def __init__(self):
        super().__init__(Employee)

    def get_by_email(self, db: Session, email: str, organization_id: UUID) -> Optional[Employee]:
        """Fetches an employee by email, scoped by organization."""
        return db.query(Employee).filter(
            Employee.email == email,
            Employee.organization_id == organization_id,
            Employee.is_deleted == False
        ).first()


class RoleRepository(BaseRepository[Role]):
    def __init__(self):
        super().__init__(Role)

    def get_by_name(self, db: Session, name: str, organization_id: UUID) -> Optional[Role]:
        """Fetches a role by name, scoped by organization."""
        return db.query(Role).filter(
            Role.name == name,
            Role.organization_id == organization_id,
            Role.is_deleted == False
        ).first()


class PermissionRepository(BaseRepository[Permission]):
    def __init__(self):
        super().__init__(Permission)

    def get_by_name(self, db: Session, name: str, organization_id: UUID) -> Optional[Permission]:
        """Fetches a permission by name, scoped by organization."""
        return db.query(Permission).filter(
            Permission.name == name,
            Permission.organization_id == organization_id,
            Permission.is_deleted == False
        ).first()
