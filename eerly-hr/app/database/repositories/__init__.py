from app.database.repositories.organization import OrganizationRepository, LocationRepository
from app.database.repositories.auth import EmployeeRepository, RoleRepository, PermissionRepository
from app.database.repositories.hr import (
    DepartmentRepository, 
    DesignationRepository, 
    ShiftRepository, 
    AttendanceRepository, 
    LeaveRepository
)
from app.database.repositories.talent import TrainingRepository, TrainingEnrollmentRepository, PerformanceRepository
from app.database.repositories.operation import AssetRepository, DocumentRepository, AuditLogRepository, NotificationRepository

# Concrete repository instances
organization_repo = OrganizationRepository()
location_repo = LocationRepository()
employee_repo = EmployeeRepository()
role_repo = RoleRepository()
permission_repo = PermissionRepository()
department_repo = DepartmentRepository()
designation_repo = DesignationRepository()
shift_repo = ShiftRepository()
attendance_repo = AttendanceRepository()
leave_repo = LeaveRepository()
training_repo = TrainingRepository()
training_enrollment_repo = TrainingEnrollmentRepository()
performance_repo = PerformanceRepository()
asset_repo = AssetRepository()
document_repo = DocumentRepository()
audit_log_repo = AuditLogRepository()
notification_repo = NotificationRepository()
