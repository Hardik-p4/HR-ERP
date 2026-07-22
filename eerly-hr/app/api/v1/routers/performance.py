from fastapi import APIRouter, Depends, status, HTTPException
from uuid import UUID
from typing import Dict, Any, List, Optional
from app.utils.query import QueryParams
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.database.models.auth import Employee
from app.database.session.session import get_db
from sqlalchemy.orm import Session
from app.services.stubs import (
    hr_review_cycle_service,
    hr_goal_service,
    hr_feedback_entry_service,
    hr_review_instance_service,
    hr_review_response_service,
    hr_calibration_adjustment_service,
    hr_pip_service,
)

router = APIRouter(tags=["Performance & Goals Management"])

def get_user_org_id(user: Employee) -> UUID:
    if user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User organization context missing"
        )
    return user.organization_id


# ----------------- REVIEW CYCLES (Admin/HR Only for writes, Read for all) -----------------

@router.post("/performance/cycles", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:cycle_write")), Depends(EntitlementRequired("performance"))])
async def create_review_cycle(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_review_cycle_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/performance/cycles", dependencies=[Depends(PermissionRequired("performance:cycle_read")), Depends(EntitlementRequired("performance"))])
async def list_review_cycles(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_review_cycle_service.list(org_id, query)


@router.get("/performance/cycles/{cycle_id}", dependencies=[Depends(PermissionRequired("performance:cycle_read")), Depends(EntitlementRequired("performance"))])
async def get_review_cycle(cycle_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_review_cycle_service.get_by_id(cycle_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review cycle not found")
    return res


@router.put("/performance/cycles/{cycle_id}", dependencies=[Depends(PermissionRequired("performance:cycle_write")), Depends(EntitlementRequired("performance"))])
async def update_review_cycle(cycle_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_review_cycle_service.update(cycle_id, org_id, data, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review cycle not found")
    return res


@router.delete("/performance/cycles/{cycle_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(PermissionRequired("performance:cycle_write")), Depends(EntitlementRequired("performance"))])
async def delete_review_cycle(cycle_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    hr_review_cycle_service.delete(cycle_id, org_id, current_user.id)


# ----------------- GOALS (Employee / Manager Scoped) -----------------

@router.post("/performance/goals", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:goal_write")), Depends(EntitlementRequired("performance"))])
async def create_goal(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    # Check that employee_id is allowed (self or report)
    emp_id = UUID(data["employee_id"]) if isinstance(data["employee_id"], str) else data["employee_id"]
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_hr = any(role.name == "Recruiter" for role in current_user.roles) # Recruiter role acts as HR
    if not is_admin and not is_hr and emp_id != current_user.id:
        # Check direct report relation
        with get_db() as db:
            from app.database.models.hr import Department
            managed_dept_ids = [d.id for d in db.query(Department).filter(Department.manager_id == current_user.id, Department.is_deleted == False).all()]
            employee_matches = db.query(Employee).filter(Employee.id == emp_id, Employee.department_id.in_(managed_dept_ids), Employee.is_deleted == False).first()
            if not employee_matches:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Can only create goals for self or direct reports")
    
    try:
        return hr_goal_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/performance/goals", dependencies=[Depends(PermissionRequired("performance:goal_read")), Depends(EntitlementRequired("performance"))])
async def list_goals(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_goal_service.list(org_id, query)


@router.get("/performance/goals/{goal_id}", dependencies=[Depends(PermissionRequired("performance:goal_read")), Depends(EntitlementRequired("performance"))])
async def get_goal(goal_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_goal_service.get_by_id(goal_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found")
    return res


@router.put("/performance/goals/{goal_id}", dependencies=[Depends(PermissionRequired("performance:goal_write")), Depends(EntitlementRequired("performance"))])
async def update_goal(goal_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_goal_service.update(goal_id, org_id, data, current_user.id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found")
    return res


@router.delete("/performance/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(PermissionRequired("performance:goal_write")), Depends(EntitlementRequired("performance"))])
async def delete_goal(goal_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    hr_goal_service.delete(goal_id, org_id, current_user.id)


# ----------------- CONTINUOUS FEEDBACK (Author/Subject/Manager Scoped) -----------------

@router.post("/performance/feedback", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:feedback_write")), Depends(EntitlementRequired("performance"))])
async def create_feedback(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_feedback_entry_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/performance/feedback", dependencies=[Depends(PermissionRequired("performance:feedback_read")), Depends(EntitlementRequired("performance"))])
async def list_feedback(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_feedback_entry_service.list(org_id, query)


@router.get("/performance/feedback/{feedback_id}", dependencies=[Depends(PermissionRequired("performance:feedback_read")), Depends(EntitlementRequired("performance"))])
async def get_feedback(feedback_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_feedback_entry_service.get_by_id(feedback_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback entry not found")
    return res


# ----------------- REVIEW INSTANCES (Admin/HR/Manager/Employee Scoped) -----------------

@router.post("/performance/instances", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:review_write")), Depends(EntitlementRequired("performance"))])
async def create_review_instance(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_review_instance_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/performance/instances", dependencies=[Depends(PermissionRequired("performance:review_read")), Depends(EntitlementRequired("performance"))])
async def list_review_instances(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_review_instance_service.list(org_id, query)


@router.get("/performance/instances/{instance_id}", dependencies=[Depends(PermissionRequired("performance:review_read")), Depends(EntitlementRequired("performance"))])
async def get_review_instance(instance_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_review_instance_service.get_by_id(instance_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review instance not found")
    return res


# ----------------- REVIEW RESPONSES (Reviewers Only for writes, Scoped read) -----------------

@router.post("/performance/instances/{instance_id}/responses", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:review_write")), Depends(EntitlementRequired("performance"))])
async def submit_review_response(instance_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    data["review_instance_id"] = str(instance_id)
    try:
        return hr_review_response_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ----------------- FINALIZE (Manager/HR/Admin Only) -----------------

@router.post("/performance/instances/{instance_id}/finalize", dependencies=[Depends(PermissionRequired("performance:review_write")), Depends(EntitlementRequired("performance"))])
async def finalize_review_instance(instance_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    
    # Enforce Manager/HR/Admin only
    is_admin = any(role.name == "Administrator" for role in current_user.roles)
    is_hr = any(role.name == "Recruiter" for role in current_user.roles)
    
    # Retrieve instance to check manager context
    inst = hr_review_instance_service.get_by_id(instance_id, org_id)
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review instance not found")
        
    if not is_admin and not is_hr:
        # Check direct report relation (only direct manager can finalize)
        emp_id = UUID(inst["employee_id"]) if isinstance(inst["employee_id"], str) else inst["employee_id"]
        with get_db() as db:
            from app.database.models.hr import Department
            managed_dept_ids = [d.id for d in db.query(Department).filter(Department.manager_id == current_user.id, Department.is_deleted == False).all()]
            employee_matches = db.query(Employee).filter(Employee.id == emp_id, Employee.department_id.in_(managed_dept_ids), Employee.is_deleted == False).first()
            if not employee_matches:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Only direct manager or HR can finalize review")

    try:
        return hr_review_instance_service.finalize(instance_id, org_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ----------------- CALIBRATION ADJUSTMENTS (HR/Admin/Manager only) -----------------

@router.post("/performance/calibration", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:calibrate")), Depends(EntitlementRequired("performance"))])
async def create_calibration_adjustment(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_calibration_adjustment_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/performance/calibration", dependencies=[Depends(PermissionRequired("performance:calibrate")), Depends(EntitlementRequired("performance"))])
async def list_calibration_adjustments(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_calibration_adjustment_service.list(org_id, query)


# ----------------- Performance Improvement Plans (PIPs) (Manager/HR/Admin only for write, Scoped read) -----------------

@router.post("/performance/pips", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:pip_write")), Depends(EntitlementRequired("performance"))])
async def create_pip(data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_pip_service.create(org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/performance/pips", dependencies=[Depends(PermissionRequired("performance:pip_read")), Depends(EntitlementRequired("performance"))])
async def list_pips(query: QueryParams = Depends(), current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    return hr_pip_service.list(org_id, query)


@router.get("/performance/pips/{pip_id}", dependencies=[Depends(PermissionRequired("performance:pip_read")), Depends(EntitlementRequired("performance"))])
async def get_pip(pip_id: UUID, current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    res = hr_pip_service.get_by_id(pip_id, org_id)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PIP not found")
    return res


@router.post("/performance/pips/{pip_id}/checkins", status_code=status.HTTP_201_CREATED, dependencies=[Depends(PermissionRequired("performance:pip_write")), Depends(EntitlementRequired("performance"))])
async def add_pip_checkin(pip_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    try:
        return hr_pip_service.add_checkin(pip_id, org_id, data, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/performance/pips/{pip_id}/close", dependencies=[Depends(PermissionRequired("performance:pip_write")), Depends(EntitlementRequired("performance"))])
async def close_pip(pip_id: UUID, data: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = get_user_org_id(current_user)
    outcome = data.get("outcome")
    if not outcome:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="outcome is required")
    try:
        return hr_pip_service.close_pip(pip_id, org_id, outcome, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
