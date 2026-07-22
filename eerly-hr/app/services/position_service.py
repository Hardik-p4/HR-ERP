from datetime import date
from typing import List, Optional
from uuid import UUID
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.database.models.position import HRPosition, HRPositionAssignment
from app.database.models.hr import Department
from app.database.models.auth import Employee
from app.services.pipeline import execute_write_pipeline


def _get_actor(db: Session, organization_id: UUID, actor_id: Optional[UUID]) -> Employee:
    if actor_id:
        actor = db.query(Employee).filter(
            Employee.id == actor_id,
            Employee.organization_id == organization_id,
            Employee.is_deleted == False
        ).first()
        if actor:
            return actor

    actor = Employee(id=actor_id, organization_id=organization_id)
    return actor


def create_position(
    db: Session,
    organization_id: UUID,
    title: str,
    department_id: UUID,
    cost_center: str,
    budgeted_headcount: int = 1,
    legal_entity_id: Optional[UUID] = None,
    job_grade_id: Optional[UUID] = None,
    reports_to_position_id: Optional[UUID] = None,
    actor_id: Optional[UUID] = None,
) -> HRPosition:
    actor = _get_actor(db, organization_id, actor_id)

    dept = db.query(Department).filter(
        Department.id == department_id,
        Department.organization_id == organization_id,
        Department.is_deleted == False
    ).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")

    if reports_to_position_id:
        parent_pos = db.query(HRPosition).filter(
            HRPosition.id == reports_to_position_id,
            HRPosition.organization_id == organization_id,
            HRPosition.is_deleted == False
        ).first()
        if not parent_pos:
            raise HTTPException(status_code=404, detail="Parent position not found")

    def repo_execution():
        position = HRPosition(
            organization_id=organization_id,
            title=title,
            department_id=department_id,
            cost_center=cost_center,
            budgeted_headcount=max(1, budgeted_headcount),
            legal_entity_id=legal_entity_id,
            job_grade_id=job_grade_id,
            reports_to_position_id=reports_to_position_id,
            status="Open",
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(position)
        db.flush()
        return position

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="CREATE_POSITION",
        audit_entity_name="HRPosition",
        domain_event_fn=lambda res: None,
    )


def list_positions(
    db: Session,
    organization_id: UUID,
    department_id: Optional[UUID] = None,
    status: Optional[str] = None
) -> List[HRPosition]:
    query = db.query(HRPosition).filter(
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    )
    if department_id:
        query = query.filter(HRPosition.department_id == department_id)
    if status:
        query = query.filter(HRPosition.status == status)
    return query.all()


def list_vacant_positions(db: Session, organization_id: UUID) -> List[HRPosition]:
    return db.query(HRPosition).filter(
        HRPosition.organization_id == organization_id,
        HRPosition.status.in_(["Open", "Frozen"]),
        HRPosition.is_deleted == False
    ).all()


def get_position(db: Session, organization_id: UUID, position_id: UUID) -> HRPosition:
    pos = db.query(HRPosition).filter(
        HRPosition.id == position_id,
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")
    return pos


def update_position(
    db: Session,
    organization_id: UUID,
    position_id: UUID,
    title: Optional[str] = None,
    cost_center: Optional[str] = None,
    budgeted_headcount: Optional[int] = None,
    status: Optional[str] = None,
    actor_id: Optional[UUID] = None,
) -> HRPosition:
    actor = _get_actor(db, organization_id, actor_id)

    pos = db.query(HRPosition).filter(
        HRPosition.id == position_id,
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")

    def repo_execution():
        if title:
            pos.title = title
        if cost_center:
            pos.cost_center = cost_center
        if budgeted_headcount is not None:
            pos.budgeted_headcount = max(1, budgeted_headcount)
        if status:
            pos.status = status
        pos.updated_by = actor_id
        db.flush()
        return pos

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="UPDATE_POSITION",
        audit_entity_name="HRPosition",
        domain_event_fn=lambda res: None,
    )


def delete_position(db: Session, organization_id: UUID, position_id: UUID, actor_id: Optional[UUID] = None) -> bool:
    actor = _get_actor(db, organization_id, actor_id)

    pos = db.query(HRPosition).filter(
        HRPosition.id == position_id,
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")

    def repo_execution():
        pos.is_deleted = True
        pos.updated_by = actor_id
        db.flush()
        return True

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="DELETE_POSITION",
        audit_entity_name="HRPosition",
        domain_event_fn=lambda res: None,
    )


def assign_employee_to_position(
    db: Session,
    organization_id: UUID,
    position_id: UUID,
    employee_id: UUID,
    assigned_from: Optional[date] = None,
    actor_id: Optional[UUID] = None,
) -> HRPositionAssignment:
    today = assigned_from or date.today()
    actor = _get_actor(db, organization_id, actor_id)

    pos = db.query(HRPosition).filter(
        HRPosition.id == position_id,
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")

    emp = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.organization_id == organization_id,
        Employee.is_deleted == False
    ).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    def repo_execution():
        # 1. End active assignment on this position
        active_pos_assignments = db.query(HRPositionAssignment).filter(
            HRPositionAssignment.position_id == position_id,
            HRPositionAssignment.assigned_to.is_(None),
            HRPositionAssignment.is_deleted == False
        ).all()
        for passign in active_pos_assignments:
            passign.assigned_to = today
            passign.updated_by = actor_id

        # 2. End active assignment for this employee anywhere else
        active_emp_assignments = db.query(HRPositionAssignment).filter(
            HRPositionAssignment.employee_id == employee_id,
            HRPositionAssignment.assigned_to.is_(None),
            HRPositionAssignment.is_deleted == False
        ).all()
        for eassign in active_emp_assignments:
            eassign.assigned_to = today
            eassign.updated_by = actor_id

        # 3. Create new assignment
        new_assignment = HRPositionAssignment(
            organization_id=organization_id,
            position_id=position_id,
            employee_id=employee_id,
            assigned_from=today,
            assigned_to=None,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(new_assignment)

        # 4. Update Position Status if filled
        active_count = db.query(HRPositionAssignment).filter(
            HRPositionAssignment.position_id == position_id,
            HRPositionAssignment.assigned_to.is_(None),
            HRPositionAssignment.is_deleted == False
        ).count() + 1

        if active_count >= pos.budgeted_headcount:
            pos.status = "Filled"
            pos.updated_by = actor_id

        db.flush()
        return new_assignment

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="ASSIGN_POSITION_EMPLOYEE",
        audit_entity_name="HRPositionAssignment",
        domain_event_fn=lambda res: None,
    )


def vacate_position(
    db: Session,
    organization_id: UUID,
    position_id: UUID,
    actor_id: Optional[UUID] = None,
) -> bool:
    today = date.today()
    actor = _get_actor(db, organization_id, actor_id)

    pos = db.query(HRPosition).filter(
        HRPosition.id == position_id,
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")

    def repo_execution():
        active_assignments = db.query(HRPositionAssignment).filter(
            HRPositionAssignment.position_id == position_id,
            HRPositionAssignment.assigned_to.is_(None),
            HRPositionAssignment.is_deleted == False
        ).all()

        for assign in active_assignments:
            assign.assigned_to = today
            assign.updated_by = actor_id

        pos.status = "Open"
        pos.updated_by = actor_id
        db.flush()
        return True

    return execute_write_pipeline(
        db=db,
        actor=actor,
        input_validation_fn=lambda: None,
        business_validation_fn=lambda: None,
        duplicate_detection_fn=lambda: None,
        permission_name="employee:write",
        entitlement_name="basic_hr",
        approval_validation_fn=None,
        repository_transaction_fn=repo_execution,
        audit_action="VACATE_POSITION",
        audit_entity_name="HRPosition",
        domain_event_fn=lambda res: None,
    )


def get_position_assignments(db: Session, organization_id: UUID, position_id: UUID) -> List[HRPositionAssignment]:
    pos = db.query(HRPosition).filter(
        HRPosition.id == position_id,
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")

    return db.query(HRPositionAssignment).filter(
        HRPositionAssignment.position_id == position_id,
        HRPositionAssignment.organization_id == organization_id,
        HRPositionAssignment.is_deleted == False
    ).order_by(HRPositionAssignment.assigned_from.desc()).all()
