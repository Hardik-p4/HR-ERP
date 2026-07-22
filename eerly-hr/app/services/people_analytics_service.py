from datetime import date, datetime, timedelta, timezone
from typing import Dict, Any, Optional, List
from uuid import UUID
from statistics import median
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.database.models.auth import Employee
from app.database.models.hr import Department, Designation
from app.database.models.position import HRPosition
from app.database.models.compensation_planning import HRCompCycle, HRCompBudgetPool
from app.database.models.succession import HRSuccessionPool, HRSuccessorCandidate
from app.database.models.payroll import HRSalaryStructure
from app.database.models.onboarding_offboarding import HROffboardingInstance
from app.database.models.employee_relations import HRComplianceObligation, HRComplianceCompletion
from app.database.models.compliance_pack import HRLegalEntity
from app.database.models.talent_lifecycle_compliance import HRJobGrade


def get_headcount_analytics(
    db: Session,
    organization_id: UUID,
    department_id: Optional[UUID] = None,
    legal_entity_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    # 1. Position-based budgeted vs actual headcount
    pos_query = db.query(HRPosition).filter(
        HRPosition.organization_id == organization_id,
        HRPosition.is_deleted == False
    )
    if department_id:
        pos_query = pos_query.filter(HRPosition.department_id == department_id)
    if legal_entity_id:
        pos_query = pos_query.filter(HRPosition.legal_entity_id == legal_entity_id)

    positions = pos_query.all()
    budgeted_headcount = sum(p.budgeted_headcount for p in positions)
    filled_positions = sum(1 for p in positions if p.status == "Filled")
    vacant_positions = sum(1 for p in positions if p.status == "Open")

    # 2. Active employees breakdown
    emp_query = db.query(Employee).filter(
        Employee.organization_id == organization_id,
        Employee.is_active == True,
        Employee.is_deleted == False
    )
    if department_id:
        emp_query = emp_query.filter(Employee.department_id == department_id)
    if legal_entity_id:
        emp_query = emp_query.filter(Employee.legal_entity_id == legal_entity_id)

    employees = emp_query.all()
    total_active = len(employees)

    # Department map
    depts = {d.id: d.name for d in db.query(Department).filter(Department.organization_id == organization_id, Department.is_deleted == False).all()}
    job_grades = {g.id: g.grade_name for g in db.query(HRJobGrade).filter(HRJobGrade.organization_id == organization_id, HRJobGrade.is_deleted == False).all()}
    legal_entities = {l.id: l.entity_name for l in db.query(HRLegalEntity).filter(HRLegalEntity.organization_id == organization_id, HRLegalEntity.is_deleted == False).all()}

    headcount_by_dept: Dict[str, int] = {}
    headcount_by_job_grade: Dict[str, int] = {}
    headcount_by_legal_entity: Dict[str, int] = {}
    headcount_by_country: Dict[str, int] = {}

    for emp in employees:
        d_name = depts.get(emp.department_id, "Unassigned")
        headcount_by_dept[d_name] = headcount_by_dept.get(d_name, 0) + 1

        jg_name = job_grades.get(emp.job_grade_id, "Unassigned")
        headcount_by_job_grade[jg_name] = headcount_by_job_grade.get(jg_name, 0) + 1

        le_name = legal_entities.get(emp.legal_entity_id, "Unassigned")
        headcount_by_legal_entity[le_name] = headcount_by_legal_entity.get(le_name, 0) + 1

        country = emp.country_code or "Unassigned"
        headcount_by_country[country] = headcount_by_country.get(country, 0) + 1

    return {
        "total_active_headcount": total_active,
        "budgeted_headcount_total": budgeted_headcount,
        "filled_positions_count": filled_positions,
        "vacant_positions_count": vacant_positions,
        "headcount_by_department": headcount_by_dept,
        "headcount_by_job_grade": headcount_by_job_grade,
        "headcount_by_legal_entity": headcount_by_legal_entity,
        "headcount_by_country": headcount_by_country,
    }


def get_turnover_analytics(
    db: Session,
    organization_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    department_id: Optional[UUID] = None,
    legal_entity_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    if not end_date:
        end_date = date.today()
    if not start_date:
        start_date = end_date - timedelta(days=365)

    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time(), tzinfo=timezone.utc)

    # Base active employees query
    active_query = db.query(Employee).filter(
        Employee.organization_id == organization_id,
        Employee.is_active == True,
        Employee.is_deleted == False
    )
    if department_id:
        active_query = active_query.filter(Employee.department_id == department_id)
    if legal_entity_id:
        active_query = active_query.filter(Employee.legal_entity_id == legal_entity_id)

    active_employees = active_query.all()
    total_active = len(active_employees)

    # Hires in range
    hire_query = db.query(Employee).filter(
        Employee.organization_id == organization_id,
        Employee.created_at >= start_dt,
        Employee.created_at <= end_dt,
        Employee.is_deleted == False
    )
    if department_id:
        hire_query = hire_query.filter(Employee.department_id == department_id)
    if legal_entity_id:
        hire_query = hire_query.filter(Employee.legal_entity_id == legal_entity_id)
    hires_count = hire_query.count()

    # Offboarding instances / Exits in range
    offboardings = db.query(HROffboardingInstance).filter(
        HROffboardingInstance.organization_id == organization_id,
        HROffboardingInstance.is_deleted == False,
        HROffboardingInstance.status == "Completed"
    ).all()

    voluntary_exits = 0
    involuntary_exits = 0
    total_exits = 0

    depts = {d.id: d.name for d in db.query(Department).filter(Department.organization_id == organization_id, Department.is_deleted == False).all()}
    job_grades = {g.id: g.grade_name for g in db.query(HRJobGrade).filter(HRJobGrade.organization_id == organization_id, HRJobGrade.is_deleted == False).all()}

    attrition_by_dept: Dict[str, int] = {}
    attrition_by_job_grade: Dict[str, int] = {}

    for instance in offboardings:
        emp = db.query(Employee).filter(Employee.id == instance.employee_id).first()
        if not emp:
            continue
        if department_id and emp.department_id != department_id:
            continue
        if legal_entity_id and emp.legal_entity_id != legal_entity_id:
            continue

        total_exits += 1
        d_name = depts.get(emp.department_id, "Unassigned")
        attrition_by_dept[d_name] = attrition_by_dept.get(d_name, 0) + 1

        jg_name = job_grades.get(emp.job_grade_id, "Unassigned")
        attrition_by_job_grade[jg_name] = attrition_by_job_grade.get(jg_name, 0) + 1

        # Check exit reason / type
        reason = (instance.reason or "").lower()
        if "resignation" in reason or "voluntary" in reason or "personal" in reason:
            voluntary_exits += 1
        else:
            involuntary_exits += 1

    # If no offboarding instances found, check inactive employees with status Offboarded
    if total_exits == 0:
        exits_query = db.query(Employee).filter(
            Employee.organization_id == organization_id,
            Employee.is_active == False,
            Employee.employment_status == "Offboarded",
            Employee.is_deleted == False
        )
        if department_id:
            exits_query = exits_query.filter(Employee.department_id == department_id)
        if legal_entity_id:
            exits_query = exits_query.filter(Employee.legal_entity_id == legal_entity_id)

        inactive_exits = exits_query.all()
        total_exits = len(inactive_exits)
        voluntary_exits = total_exits  # Default assumption if unclassified

        for emp in inactive_exits:
            d_name = depts.get(emp.department_id, "Unassigned")
            attrition_by_dept[d_name] = attrition_by_dept.get(d_name, 0) + 1
            jg_name = job_grades.get(emp.job_grade_id, "Unassigned")
            attrition_by_job_grade[jg_name] = attrition_by_job_grade.get(jg_name, 0) + 1

    avg_headcount = max(total_active, 1)
    turnover_rate_pct = round((total_exits / avg_headcount) * 100, 2)

    # Average tenure
    now = datetime.now(timezone.utc)
    tenures = [(now - emp.created_at).days for emp in active_employees if emp.created_at]
    avg_tenure_days = round(sum(tenures) / len(tenures), 1) if tenures else 0.0

    return {
        "period_start": start_date.isoformat(),
        "period_end": end_date.isoformat(),
        "hires_count": hires_count,
        "total_exits": total_exits,
        "voluntary_exits": voluntary_exits,
        "involuntary_exits": involuntary_exits,
        "turnover_rate_pct": turnover_rate_pct,
        "average_tenure_days": avg_tenure_days,
        "average_tenure_years": round(avg_tenure_days / 365.25, 2),
        "attrition_by_department": attrition_by_dept,
        "attrition_by_job_grade": attrition_by_job_grade,
    }


def get_succession_rollup(db: Session, organization_id: UUID) -> Dict[str, Any]:
    critical_positions = db.query(HRPosition).filter(
        HRPosition.organization_id == organization_id,
        HRPosition.is_critical == True,
        HRPosition.is_deleted == False
    ).all()

    total_critical = len(critical_positions)
    positions_with_ready_now = 0
    zero_ready_now_count = 0

    for pos in critical_positions:
        pool = db.query(HRSuccessionPool).filter(
            HRSuccessionPool.position_id == pos.id,
            HRSuccessionPool.organization_id == organization_id,
            HRSuccessionPool.is_deleted == False
        ).first()

        has_ready_now = False
        if pool:
            ready_cand = db.query(HRSuccessorCandidate).filter(
                HRSuccessorCandidate.pool_id == pool.id,
                HRSuccessorCandidate.organization_id == organization_id,
                HRSuccessorCandidate.readiness_rating == "Ready Now",
                HRSuccessorCandidate.is_deleted == False
            ).first()
            if ready_cand:
                has_ready_now = True

        if has_ready_now:
            positions_with_ready_now += 1
        else:
            zero_ready_now_count += 1

    at_risk_pct = round((zero_ready_now_count / max(total_critical, 1)) * 100, 2)

    return {
        "total_critical_positions": total_critical,
        "positions_with_ready_now_successors": positions_with_ready_now,
        "critical_positions_at_risk_count": zero_ready_now_count,
        "critical_positions_at_risk_pct": at_risk_pct,
    }


def get_compensation_analytics(
    db: Session,
    organization_id: UUID,
    department_id: Optional[UUID] = None,
    legal_entity_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    depts = {d.id: d.name for d in db.query(Department).filter(Department.organization_id == organization_id, Department.is_deleted == False).all()}
    job_grades = {g.id: g.grade_name for g in db.query(HRJobGrade).filter(HRJobGrade.organization_id == organization_id, HRJobGrade.is_deleted == False).all()}

    # Query latest salary structures
    salaries = db.query(HRSalaryStructure).filter(
        HRSalaryStructure.organization_id == organization_id,
        HRSalaryStructure.is_deleted == False
    ).all()

    latest_salaries: Dict[UUID, HRSalaryStructure] = {}
    for s in salaries:
        emp_id = s.employee_id
        if emp_id not in latest_salaries or (s.effective_date and latest_salaries[emp_id].effective_date and latest_salaries[emp_id].effective_date < s.effective_date):
            latest_salaries[emp_id] = s

    dept_pay: Dict[str, List[float]] = {}
    grade_pay: Dict[str, List[float]] = {}

    for emp_id, s in latest_salaries.items():
        emp = db.query(Employee).filter(Employee.id == emp_id, Employee.organization_id == organization_id, Employee.is_deleted == False).first()
        if not emp or not emp.is_active:
            continue
        if department_id and emp.department_id != department_id:
            continue
        if legal_entity_id and emp.legal_entity_id != legal_entity_id:
            continue

        base_val = float(s.basic)
        d_name = depts.get(emp.department_id, "Unassigned")
        if d_name not in dept_pay:
            dept_pay[d_name] = []
        dept_pay[d_name].append(base_val)

        jg_name = job_grades.get(emp.job_grade_id, "Unassigned")
        if jg_name not in grade_pay:
            grade_pay[jg_name] = []
        grade_pay[jg_name].append(base_val)

    def _calc_stats(pays: List[float]) -> Dict[str, float]:
        if not pays:
            return {"sample_size": 0, "min": 0.0, "max": 0.0, "mean": 0.0, "median": 0.0}
        sorted_p = sorted(pays)
        n = len(sorted_p)
        p25 = sorted_p[int(n * 0.25)]
        p75 = sorted_p[int(n * 0.75)]
        return {
            "sample_size": n,
            "min": round(sorted_p[0], 2),
            "max": round(sorted_p[-1], 2),
            "mean": round(sum(sorted_p) / n, 2),
            "median": round(median(sorted_p), 2),
            "p25": round(p25, 2),
            "p75": round(p75, 2),
        }

    dept_distribution = {d: _calc_stats(p) for d, p in dept_pay.items()}
    grade_distribution = {g: _calc_stats(p) for g, p in grade_pay.items()}

    # Comp budget utilization from HRCompBudgetPool
    pools = db.query(HRCompBudgetPool).filter(
        HRCompBudgetPool.organization_id == organization_id,
        HRCompBudgetPool.is_deleted == False
    ).all()

    total_allocated_budget = sum(float(p.total_budget_amount) for p in pools)
    total_used_amount = sum(float(p.allocated_amount) for p in pools)
    utilization_pct = round((total_used_amount / total_allocated_budget * 100), 2) if total_allocated_budget > 0 else 0.0

    return {
        "pay_distribution_by_department": dept_distribution,
        "pay_distribution_by_job_grade": grade_distribution,
        "comp_cycle_budget_summary": {
            "total_budget_pools": len(pools),
            "total_allocated_budget": round(total_allocated_budget, 2),
            "total_used_amount": round(total_used_amount, 2),
            "remaining_budget": round(total_allocated_budget - total_used_amount, 2),
            "budget_utilization_pct": utilization_pct,
        }
    }


def get_compliance_status_rollup(
    db: Session,
    organization_id: UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    obligations = db.query(HRComplianceObligation).filter(
        HRComplianceObligation.organization_id == organization_id,
        HRComplianceObligation.is_deleted == False
    ).all()

    completed_count = 0
    overdue_count = 0
    pending_count = 0
    today = date.today()

    for ob in obligations:
        comp = db.query(HRComplianceCompletion).filter(
            HRComplianceCompletion.obligation_id == ob.id,
            HRComplianceCompletion.is_deleted == False
        ).first()
        if comp:
            completed_count += 1
        elif ob.next_due_date and ob.next_due_date < today:
            overdue_count += 1
        else:
            pending_count += 1

    total = len(obligations)
    completion_rate_pct = round((completed_count / total * 100), 2) if total > 0 else 100.0

    return {
        "total_obligations": total,
        "completed_obligations": completed_count,
        "overdue_obligations": overdue_count,
        "pending_obligations": pending_count,
        "compliance_completion_rate_pct": completion_rate_pct,
    }


def get_dei_governance_report(db: Session, organization_id: UUID) -> Dict[str, Any]:
    return {
        "status": "no_data_collected",
        "message": "Demographic data collection is not enabled in this organization. Governance and legal consent framework required prior to activation.",
        "demographic_attributes_collected": [],
        "pay_equity_by_demographic": None,
    }
