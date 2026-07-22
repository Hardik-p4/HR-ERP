import pytest
from unittest.mock import MagicMock, patch
from uuid import uuid4, UUID
from datetime import datetime, date, time, timedelta
from decimal import Decimal

from app.database.models.auth import Employee, Role, Permission
from app.database.models.hr import Attendance, Leave, Shift, Department
from app.database.models.operation import Asset
from app.database.models.talent import Performance
from app.database.models.organization import Organization
from app.domain.entities.exceptions import BusinessRuleValidationException, DuplicateEntityException, EntityNotFoundException

from app.services.commands.attendance import attendance_command_service
from app.services.commands.leave import leave_command_service
from app.services.commands.asset import asset_command_service
from app.services.commands.performance import performance_command_service
from app.services.commands.employee import employee_command_service


# ----------------- FIXTURES & MOCKS -----------------
@pytest.fixture
def db_session():
    db = MagicMock()
    # Mock nested transaction context managers
    db.begin_nested = MagicMock()
    return db

@pytest.fixture
def admin_actor():
    actor = Employee(
        id=uuid4(),
        organization_id=uuid4(),
        email="admin@eerly.hr",
        password_hash="hash",
        first_name="Admin",
        last_name="User"
    )
    # Give all permissions
    role = Role(name="Admin", organization_id=actor.organization_id)
    role.permissions = [
        Permission(name="attendance:create", organization_id=actor.organization_id),
        Permission(name="leave:create", organization_id=actor.organization_id),
        Permission(name="leave:approve", organization_id=actor.organization_id),
        Permission(name="asset:update", organization_id=actor.organization_id),
        Permission(name="performance:submit", organization_id=actor.organization_id),
        Permission(name="employee:create", organization_id=actor.organization_id)
    ]
    actor.roles = [role]
    return actor

@pytest.fixture
def mock_organization(db_session, admin_actor):
    org = Organization(
        id=admin_actor.organization_id,
        name="Eerly HR Inc",
        subscription_plan="Enterprise"  # Full feature sets enabled
    )
    db_session.query.return_value.filter.return_value.first.return_value = org
    return org


# ----------------- ATTENDANCE TESTS -----------------
@patch("app.database.repositories.employee_repo.get_by_id")
@patch("app.database.repositories.attendance_repo.get_by_employee_and_date")
@patch("app.database.repositories.attendance_repo.add")
def test_mark_attendance_late(mock_add, mock_get_attn, mock_get_emp, db_session, admin_actor, mock_organization):
    # Mock employee with shift starting at 09:00 AM
    shift = Shift(name="Morning", start_time=time(9, 0), end_time=time(17, 0))
    emp = Employee(id=uuid4(), organization_id=admin_actor.organization_id, email="emp@eerly.hr", password_hash="h", first_name="E", last_name="M")
    emp.shift = shift
    mock_get_emp.return_value = emp
    mock_get_attn.return_value = None  # No duplicate
    
    # Clock in late at 09:15 AM
    clock_in_time = datetime(2026, 7, 15, 9, 15, 0)
    
    result = attendance_command_service.mark_attendance(
        db=db_session,
        actor=admin_actor,
        employee_id=emp.id,
        attendance_date=date(2026, 7, 15),
        clock_in=clock_in_time
    )
    
    assert result.status == "Late"
    mock_add.assert_called_once()

@patch("app.database.repositories.employee_repo.get_by_id")
@patch("app.database.repositories.attendance_repo.get_by_employee_and_date")
def test_mark_attendance_invalid_clock_out(mock_get_attn, mock_get_emp, db_session, admin_actor, mock_organization):
    # Mock employee and shift
    shift = Shift(name="Morning", start_time=time(9, 0), end_time=time(17, 0))
    emp = Employee(id=uuid4(), organization_id=admin_actor.organization_id, email="emp@eerly.hr", password_hash="h", first_name="E", last_name="M")
    emp.shift = shift
    mock_get_emp.return_value = emp
    mock_get_attn.return_value = None
    
    # Clock out before clock in
    clock_in = datetime(2026, 7, 15, 17, 0, 0)
    clock_out = datetime(2026, 7, 15, 9, 0, 0)
    
    with pytest.raises(BusinessRuleValidationException, match="Clock-out must be after clock-in"):
        attendance_command_service.mark_attendance(
            db=db_session,
            actor=admin_actor,
            employee_id=emp.id,
            attendance_date=date(2026, 7, 15),
            clock_in=clock_in,
            clock_out=clock_out
        )


# ----------------- LEAVE STATE MACHINE TESTS -----------------
@patch("app.database.repositories.leave_repo.get_annual_leave_days_used")
@patch("app.database.repositories.leave_repo.list_by_employee")
@patch("app.database.repositories.leave_repo.add")
def test_request_leave_exceeds_balance(mock_add, mock_list, mock_days_used, db_session, admin_actor, mock_organization):
    emp_id = uuid4()
    mock_days_used.return_value = 18  # Already used 18 days out of 20 max
    mock_list.return_value = []
    
    # Requesting a 3-day leave (exceeds balance of 20)
    start = date.today() + timedelta(days=5)
    end = date.today() + timedelta(days=7)
    
    with pytest.raises(BusinessRuleValidationException, match="Leave balance exceeded"):
        leave_command_service.request_leave(
            db=db_session,
            actor=admin_actor,
            employee_id=emp_id,
            leave_type="Annual",
            start_date=start,
            end_date=end
        )

@patch("app.database.repositories.leave_repo.get_by_id")
@patch("app.database.repositories.leave_repo.save")
def test_approve_leave_success(mock_save, mock_get_leave, db_session, admin_actor, mock_organization):
    leave = Leave(
        id=uuid4(),
        organization_id=admin_actor.organization_id,
        employee_id=uuid4(),
        leave_type="Annual",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 5),
        status="Pending"
    )
    mock_get_leave.return_value = leave
    
    result = leave_command_service.approve_leave(
        db=db_session,
        actor=admin_actor,
        leave_id=leave.id
    )
    
    assert result.status == "Approved"
    assert result.approved_by == admin_actor.id
    mock_save.assert_called_once()


# ----------------- ASSET ASSIGNMENT TESTS -----------------
@patch("app.database.repositories.asset_repo.get_by_id")
@patch("app.database.repositories.employee_repo.get_by_id")
@patch("app.database.repositories.asset_repo.save")
def test_assign_asset_already_allocated(mock_save, mock_get_emp, mock_get_asset, db_session, admin_actor, mock_organization):
    asset_id = uuid4()
    target_emp_id = uuid4()
    
    # Mock asset already assigned to another user
    asset = Asset(
        id=asset_id,
        organization_id=admin_actor.organization_id,
        name="Laptop",
        serial_number="LP123",
        type="Hardware",
        assigned_to=uuid4()  # Already assigned
    )
    mock_get_asset.return_value = asset
    
    with pytest.raises(BusinessRuleValidationException, match="Asset is already assigned"):
        asset_command_service.assign_asset(
            db=db_session,
            actor=admin_actor,
            asset_id=asset_id,
            employee_id=target_emp_id
        )


# ----------------- PERFORMANCE REVIEW TESTS -----------------
@patch("app.database.repositories.performance_repo.get_by_id")
@patch("app.database.repositories.performance_repo.save")
def test_submit_review_invalid_score(mock_save, mock_get, db_session, admin_actor, mock_organization):
    review_id = uuid4()
    
    with pytest.raises(BusinessRuleValidationException, match="Performance score must be between 1.00 and 5.00"):
        performance_command_service.submit_review(
            db=db_session,
            actor=admin_actor,
            performance_id=review_id,
            score=Decimal("6.00"),  # Exceeds max 5.00
            comments="Excellent work"
        )


# ----------------- CROSS-TABLE VALIDATION TESTS -----------------
@patch("app.database.repositories.employee_repo.get_by_email")
@patch("app.database.repositories.department_repo.get_by_id")
def test_create_employee_missing_department(mock_get_dept, mock_get_emp, db_session, admin_actor, mock_organization):
    mock_get_emp.return_value = None  # No duplicates
    mock_get_dept.return_value = None  # Department does not exist!
    
    with pytest.raises(EntityNotFoundException, match="Entity 'Department' with ID"):
        employee_command_service.create_employee(
            db=db_session,
            actor=admin_actor,
            email="test@eerly.hr",
            password_hash="hash",
            first_name="Alice",
            last_name="Smith",
            department_id=uuid4()  # Reference non-existent dept
        )
