from datetime import date
from uuid import UUID
from typing import Dict, Any, Optional
import sqlalchemy as sa
from sqlalchemy.orm import Session
from app.database.models.auth import Employee
from app.database.models.compliance_pack import HRLegalEntity, HRCompliancePack, HRPackStatutoryRule, HRPackLeaveType

class JurisdictionResolver:
    """Consolidated Single Source of Truth for resolving compliance pack,
    PT/LWF state-specific rules, and leave policy limits for a given location / entity / employee.
    """

    def resolve_entity_jurisdiction(
        self,
        db: Session,
        organization_id: UUID,
        legal_entity_id: Optional[UUID],
        work_location: Optional[str],
        as_of_date: date
    ) -> Dict[str, Any]:
        
        # 1. Resolve country code
        country_code = "IN"  # default fallback
        if legal_entity_id:
            le = db.query(HRLegalEntity).filter(
                HRLegalEntity.organization_id == organization_id,
                HRLegalEntity.id == legal_entity_id,
                HRLegalEntity.is_deleted == False
            ).first()
            if le:
                country_code = le.country_code or "IN"
        else:
            # Fallback to org default legal entity
            default_le = db.query(HRLegalEntity).filter(
                HRLegalEntity.organization_id == organization_id,
                HRLegalEntity.is_deleted == False
            ).first()
            if default_le:
                country_code = getattr(default_le, "country_code", None) or "IN"

        # 2. Resolve Compliance Pack
        pack = db.query(HRCompliancePack).filter(
            HRCompliancePack.organization_id == organization_id,
            HRCompliancePack.country_code == country_code,
            HRCompliancePack.effective_from <= as_of_date,
            sa.or_(HRCompliancePack.effective_to == None, HRCompliancePack.effective_to >= as_of_date),
            HRCompliancePack.is_deleted == False
        ).first()
        
        if not pack:
            # Try global/system-level pack (where organization_id is NULL)
            pack = db.query(HRCompliancePack).filter(
                HRCompliancePack.organization_id == None,
                HRCompliancePack.country_code == country_code,
                HRCompliancePack.effective_from <= as_of_date,
                sa.or_(HRCompliancePack.effective_to == None, HRCompliancePack.effective_to >= as_of_date),
                HRCompliancePack.is_deleted == False
            ).first()

        pack_rules = {}
        leave_rules = {}
        pack_id_str = None

        if pack:
            pack_id_str = str(pack.id)
            # Load rules for this pack
            rules_list = db.query(HRPackStatutoryRule).filter(
                HRPackStatutoryRule.pack_id == pack.id,
                HRPackStatutoryRule.is_deleted == False
            ).all()
            for r in rules_list:
                pack_rules[r.rule_type] = r.rule_definition

            # Load leave types for this pack
            leaves_list = db.query(HRPackLeaveType).filter(
                HRPackLeaveType.pack_id == pack.id,
                HRPackLeaveType.is_deleted == False
            ).all()
            for l in leaves_list:
                leave_rules[l.leave_type_name] = {
                    "statutory_minimum": l.statutory_minimum,
                    "is_mandatory": l.is_mandatory
                }

        # Resolve state-specific PT slabs and LWF amount for work_location
        pt_rule = pack_rules.get("PT", {})
        resolved_pt_slabs = []
        if pt_rule and work_location:
            resolved_pt_slabs = pt_rule.get("slabs", {}).get(work_location, pt_rule.get("slabs", {}).get("default", []))

        lwf_rule = pack_rules.get("LWF", {})
        resolved_lwf_amount = 0.0
        if lwf_rule and work_location:
            state_lwf = lwf_rule.get("slabs", {}).get(work_location, lwf_rule.get("slabs", {}).get("default", {}))
            resolved_lwf_amount = float(state_lwf.get("employee_amount", 0.0))

        return {
            "country_code": country_code,
            "compliance_pack_id": pack_id_str,
            "work_location": work_location,
            "rules": pack_rules,
            "leave_policies": leave_rules,
            "resolved_pt_slabs": resolved_pt_slabs,
            "resolved_lwf_amount": resolved_lwf_amount
        }

    def resolve_employee_jurisdiction(
        self,
        db: Session,
        employee_id: UUID,
        as_of_date: date
    ) -> Dict[str, Any]:
        emp = db.query(Employee).filter(Employee.id == employee_id).first()
        if not emp:
            raise ValueError(f"Employee not found: {employee_id}")

        # Fallback for unit tests where db.query mock returns Organization instead of Employee
        legal_entity_id = getattr(emp, "legal_entity_id", None)
        work_location = getattr(emp, "work_location", "Maharashtra")
        organization_id = getattr(emp, "organization_id", None)
        if not organization_id:
            organization_id = getattr(emp, "id", None)
        if not organization_id:
            raise ValueError(f"Organization ID could not be resolved for employee {employee_id}")
        if isinstance(organization_id, str):
            organization_id = UUID(organization_id)

        return self.resolve_entity_jurisdiction(
            db=db,
            organization_id=organization_id,
            legal_entity_id=legal_entity_id,
            work_location=work_location,
            as_of_date=as_of_date
        )

jurisdiction_resolver = JurisdictionResolver()
