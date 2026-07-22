from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from decimal import Decimal

from app.database.session.session import get_db
from app.database.models import Employee, Department, Designation
from app.database.models.payroll import HRSalaryStructure
from app.database.models.talent import HRReviewInstance
from app.database.models.employee_relations import HRDisciplinaryAction, HRGrievance
from app.database.models.analytics_engagement_extensions import (
    HRSurveyDefinition,
    HRSurveyResponse,
    HRKudosRecord
)
from app.security.authorization.rbac import PermissionRequired, get_current_user
from app.permissions.entitlement import EntitlementRequired
from app.utils.query import QueryParams
from app.services.stubs import (
    hr_survey_definition_service,
    hr_survey_response_service,
    hr_kudos_record_service
)

router = APIRouter(tags=["Analytics & Engagement"])


# =========================================================================
# PART A: ANALYTICS & REPORTING
# =========================================================================

from app.services import people_analytics_service


@router.get("/analytics/dashboard", dependencies=[Depends(PermissionRequired("analytics:read")), Depends(EntitlementRequired("analytics"))])
async def get_analytics_dashboard(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    department_id: Optional[UUID] = Query(None),
    legal_entity_id: Optional[UUID] = Query(None),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user)
):
    org_id = current_user.organization_id
    headcount = people_analytics_service.get_headcount_analytics(db, org_id, department_id, legal_entity_id)
    turnover = people_analytics_service.get_turnover_analytics(db, org_id, start_date, end_date, department_id, legal_entity_id)

    return {
        "headcount": headcount["total_active_headcount"],
        "headcount_by_department": headcount["headcount_by_department"],
        "hires_count": turnover["hires_count"],
        "exits_count": turnover["total_exits"],
        "turnover_rate_pct": turnover["turnover_rate_pct"],
        "average_tenure_days": turnover["average_tenure_days"]
    }


@router.get("/analytics/headcount", dependencies=[Depends(PermissionRequired("analytics:read")), Depends(EntitlementRequired("analytics"))])
async def get_headcount_analytics(
    department_id: Optional[UUID] = Query(None),
    legal_entity_id: Optional[UUID] = Query(None),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user)
):
    return people_analytics_service.get_headcount_analytics(
        db=db,
        organization_id=current_user.organization_id,
        department_id=department_id,
        legal_entity_id=legal_entity_id,
    )


@router.get("/analytics/turnover", dependencies=[Depends(PermissionRequired("analytics:read")), Depends(EntitlementRequired("analytics"))])
async def get_turnover_analytics(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    department_id: Optional[UUID] = Query(None),
    legal_entity_id: Optional[UUID] = Query(None),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user)
):
    return people_analytics_service.get_turnover_analytics(
        db=db,
        organization_id=current_user.organization_id,
        start_date=start_date,
        end_date=end_date,
        department_id=department_id,
        legal_entity_id=legal_entity_id,
    )


@router.get("/analytics/succession-rollup", dependencies=[Depends(PermissionRequired("analytics:read")), Depends(EntitlementRequired("analytics"))])
async def get_succession_rollup(
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user)
):
    return people_analytics_service.get_succession_rollup(
        db=db,
        organization_id=current_user.organization_id,
    )


@router.get("/analytics/compensation", dependencies=[Depends(PermissionRequired("analytics:read")), Depends(EntitlementRequired("analytics"))])
async def get_compensation_analytics(
    department_id: Optional[UUID] = Query(None),
    legal_entity_id: Optional[UUID] = Query(None),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user)
):
    return people_analytics_service.get_compensation_analytics(
        db=db,
        organization_id=current_user.organization_id,
        department_id=department_id,
        legal_entity_id=legal_entity_id,
    )


@router.get("/analytics/compliance", dependencies=[Depends(PermissionRequired("analytics:read")), Depends(EntitlementRequired("analytics"))])
async def get_compliance_analytics(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user)
):
    return people_analytics_service.get_compliance_status_rollup(
        db=db,
        organization_id=current_user.organization_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/analytics/dei", dependencies=[Depends(PermissionRequired("analytics:read")), Depends(EntitlementRequired("analytics"))])
async def get_dei_governance_report(
    db: Session = Depends(get_db),
    current_user: Employee = Depends(get_current_user)
):
    return people_analytics_service.get_dei_governance_report(
        db=db,
        organization_id=current_user.organization_id,
    )


@router.get("/analytics/attrition-risk", dependencies=[Depends(PermissionRequired("analytics:read")), Depends(EntitlementRequired("analytics"))])
async def get_attrition_risk_scoring(db: Session = Depends(get_db), current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id

    # Rules-based attrition risk scoring for all active employees
    employees = db.query(Employee).filter(
        Employee.organization_id == org_id,
        Employee.is_active == True,
        Employee.is_deleted == False
    ).all()

    risk_report = []
    for emp in employees:
        score = 10
        reasons = []

        # 1. Tenure rule: short tenure (< 180 days) -> score +15
        tenure_days = (datetime.now(timezone.utc) - emp.created_at).days
        if tenure_days < 180:
            score += 15
            reasons.append("Short tenure (< 6 months)")

        # 2. Performance rule (Module 6)
        perf_review = db.query(HRReviewInstance).filter(
            HRReviewInstance.employee_id == emp.id,
            HRReviewInstance.organization_id == org_id,
            HRReviewInstance.is_deleted == False
        ).order_by(HRReviewInstance.created_at.desc()).first()
        if perf_review and perf_review.final_rating is not None:
            rating = float(perf_review.final_rating)
            if rating < 2.5:
                score += 30
                reasons.append(f"Low performance rating ({rating}/5.0)")
            elif rating > 4.5:
                score -= 10
                reasons.append("High performer (retention factor)")

        # 3. Disciplinary actions (Module 8)
        disc_count = db.query(HRDisciplinaryAction).filter(
            HRDisciplinaryAction.employee_id == emp.id,
            HRDisciplinaryAction.organization_id == org_id,
            HRDisciplinaryAction.is_deleted == False
        ).count()
        if disc_count > 0:
            score += (disc_count * 20)
            reasons.append(f"Active disciplinary record ({disc_count} action(s))")

        # 4. Grievances filed (Module 8)
        griev_count = db.query(HRGrievance).filter(
            HRGrievance.filed_by == emp.id,
            HRGrievance.organization_id == org_id,
            HRGrievance.is_deleted == False
        ).count()
        if griev_count > 0:
            score += (griev_count * 10)
            reasons.append(f"Filed grievances ({griev_count} complaint(s))")

        # Bound score between 0 and 100
        score = max(0, min(100, score))
        risk_level = "Low"
        if score > 70:
            risk_level = "Critical"
        elif score > 40:
            risk_level = "Medium"

        risk_report.append({
            "employee_id": str(emp.id),
            "name": f"{emp.first_name} {emp.last_name}",
            "email": emp.email,
            "risk_score": score,
            "risk_level": risk_level,
            "risk_factors": reasons
        })

    return {
        "attrition_risk_report": sorted(risk_report, key=lambda x: x["risk_score"], reverse=True)
    }


# =========================================================================
# PART B: EMPLOYEE ENGAGEMENT (Pulse Surveys & Kudos)
# =========================================================================

# Pulse Survey Definition endpoints
@router.post("/engagement/surveys", status_code=201, dependencies=[Depends(PermissionRequired("engagement:write")), Depends(EntitlementRequired("engagement"))])
async def create_survey_definition(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_survey_definition_service.create(org_id, payload, current_user.id)


@router.get("/engagement/surveys", dependencies=[Depends(PermissionRequired("engagement:read")), Depends(EntitlementRequired("engagement"))])
async def list_survey_definitions(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    return hr_survey_definition_service.list(org_id, QueryParams(limit=100))


@router.get("/engagement/surveys/{survey_id}/results", dependencies=[Depends(PermissionRequired("engagement:write")), Depends(EntitlementRequired("engagement"))])
async def get_survey_results(survey_id: UUID, db: Session = Depends(get_db), current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    survey = db.query(HRSurveyDefinition).filter(
        HRSurveyDefinition.id == survey_id,
        HRSurveyDefinition.organization_id == org_id,
        HRSurveyDefinition.is_deleted == False
    ).first()
    if not survey:
        raise HTTPException(status_code=404, detail="Survey definition not found")

    responses = db.query(HRSurveyResponse).filter(
        HRSurveyResponse.survey_id == survey_id,
        HRSurveyResponse.organization_id == org_id,
        HRSurveyResponse.is_deleted == False
    ).all()

    # Aggregate responses
    total_responses = len(responses)
    answers = {}

    for resp in responses:
        for q_id, val in resp.responses.items():
            if isinstance(val, (int, float)):
                if q_id not in answers:
                    answers[q_id] = []
                answers[q_id].append(val)

    aggregate_scores = {}
    for q_id, vals in answers.items():
        aggregate_scores[q_id] = {
            "average": round(sum(vals) / len(vals), 2),
            "min": min(vals),
            "max": max(vals),
            "sample_size": len(vals)
        }

    return {
        "survey_id": str(survey.id),
        "title": survey.title,
        "is_anonymous": survey.is_anonymous,
        "total_responses": total_responses,
        "aggregates": aggregate_scores
    }


# Survey Response submissions
@router.post("/engagement/surveys/{survey_id}/responses", status_code=201, dependencies=[Depends(PermissionRequired("engagement:read")), Depends(EntitlementRequired("engagement"))])
async def submit_survey_response(survey_id: UUID, payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    payload["survey_id"] = str(survey_id)
    return hr_survey_response_service.create(org_id, payload, current_user.id)


# Peer Kudos/Recognition feed (Low sensitivity, broadly visible)
@router.post("/engagement/kudos", status_code=201, dependencies=[Depends(PermissionRequired("engagement:read")), Depends(EntitlementRequired("engagement"))])
async def send_kudos(payload: Dict[str, Any], current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    payload["sender_employee_id"] = str(current_user.id)
    return hr_kudos_record_service.create(org_id, payload, current_user.id)


@router.get("/engagement/kudos", dependencies=[Depends(PermissionRequired("engagement:read")), Depends(EntitlementRequired("engagement"))])
async def list_kudos_feed(current_user: Employee = Depends(get_current_user)):
    org_id = current_user.organization_id
    # Sort descending by default to show latest feed
    qp = QueryParams(limit=50, sort_by="created_at", sort_order="desc")
    return hr_kudos_record_service.list(org_id, qp)
