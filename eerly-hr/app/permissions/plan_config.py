from typing import Dict, List, Any

# Subscription Plan Tiers and their associated allowed features/modules
PLAN_FEATURES: Dict[str, List[str]] = {
    "Starter": [
        "basic_hr",
        "attendance",
        "leaves"
    ],
    "Pro": [
        "basic_hr",
        "attendance",
        "leaves",
        "payroll",
        "documents",
        "notifications",
        "travel_expenses",
        "recruiting",
        "onboarding_offboarding",
        "health_safety",
        "employee_relations",
        "compliance",
        "compliance_pack",
        "analytics",
        "engagement",
        "helpdesk",
        "mobility",
        "benefits",
        "contractors",
        "fleet",
        "talent_compliance",
        "job_architecture",
        "intelligence_layer",
        "self_service_admin",
        "scale_features"
    ],
    "Enterprise": [
        "basic_hr",
        "attendance",
        "leaves",
        "payroll",
        "documents",
        "notifications",
        "performance",
        "training",
        "assets",
        "audit_logs",
        "travel_expenses",
        "recruiting",
        "onboarding_offboarding",
        "health_safety",
        "employee_relations",
        "compliance",
        "compliance_pack",
        "analytics",
        "engagement",
        "helpdesk",
        "mobility",
        "benefits",
        "contractors",
        "fleet",
        "talent_compliance",
        "job_architecture",
        "intelligence_layer",
        "self_service_admin",
        "scale_features"
    ]
}

# Capacity limits per plan
PLAN_CAPACITIES: Dict[str, Dict[str, Any]] = {
    "Starter": {
        "max_employees": 5,
        "max_storage_mb": 500
    },
    "Pro": {
        "max_employees": 100,
        "max_storage_mb": 10000
    },
    "Enterprise": {
        "max_employees": 10000,
        "max_storage_mb": 100000
    }
}
