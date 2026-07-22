from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.domain.entities.exceptions import (
    BusinessRuleValidationException,
    EntityNotFoundException,
    DuplicateEntityException,
    PermissionDeniedException,
    EntitlementException,
    ConcurrencyException
)
from app.api.v1.middleware.correlation import CorrelationMiddleware
from app.api.v1.routers.health import router as health_router
from app.api.v1.routers.core import router as core_router
from app.api.v1.routers.auth import router as auth_router
from app.api.v1.routers.hr_ops import router as hr_ops_router
from app.api.v1.routers.talent import router as talent_router
from app.api.v1.routers.system import router as system_router
from app.api.v1.routers.example import router as example_router
from app.api.v1.routers.documents import router as documents_router
from app.api.v1.routers.travel import router as travel_router
from app.api.v1.routers.expenses import router as expenses_router
from app.api.v1.routers.payroll import router as payroll_router
from app.api.v1.routers.recruiting import router as recruiting_router
from app.logging.configure import configure_logging
from app.telemetry.configure import setup_telemetry

# Initialize structured logging configuration (structlog)
configure_logging()

import asyncio
from contextlib import asynccontextmanager
from app.ai.scheduler import scheduler_loop

@asynccontextmanager
async def lifespan(app: FastAPI):
    asyncio.create_task(scheduler_loop())
    yield

app = FastAPI(
    title="Eerly HR Standalone ERP API",
    version="0.1.0",
    description="Independent Enterprise HR and Payroll ERP engine.",
    lifespan=lifespan
)

@app.exception_handler(BusinessRuleValidationException)
async def business_rule_exception_handler(request: Request, exc: BusinessRuleValidationException):
    return JSONResponse(status_code=400, content={"detail": exc.message})

@app.exception_handler(EntityNotFoundException)
async def not_found_exception_handler(request: Request, exc: EntityNotFoundException):
    return JSONResponse(status_code=404, content={"detail": exc.message})

@app.exception_handler(DuplicateEntityException)
async def duplicate_exception_handler(request: Request, exc: DuplicateEntityException):
    return JSONResponse(status_code=409, content={"detail": exc.message})

@app.exception_handler(PermissionDeniedException)
async def permission_denied_exception_handler(request: Request, exc: PermissionDeniedException):
    return JSONResponse(status_code=403, content={"detail": exc.message})

@app.exception_handler(EntitlementException)
async def entitlement_exception_handler(request: Request, exc: EntitlementException):
    return JSONResponse(status_code=403, content={"detail": exc.message})

@app.exception_handler(ConcurrencyException)
async def concurrency_exception_handler(request: Request, exc: ConcurrencyException):
    return JSONResponse(status_code=409, content={"detail": exc.message})


# Setup Prometheus telemetry middlewares and /metrics endpoint
setup_telemetry(app)

# Register Request Correlation Middleware
app.add_middleware(CorrelationMiddleware)

# Enable CORS for local console testing
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.api.v1.routers.onboarding import router as onboarding_router
from app.api.v1.routers.offboarding import router as offboarding_router
from app.api.v1.routers.performance import router as performance_router
from app.api.v1.routers.health_safety import router as health_safety_router
from app.api.v1.routers.employee_relations import er_router as employee_relations_router, compliance_router
from app.api.v1.routers.analytics_engagement import router as analytics_engagement_router
from app.api.v1.routers.extensions import router as extensions_router
from app.api.v1.routers.compliance_pack import router as compliance_pack_router
from app.api.v1.routers.talent_compliance import router as talent_compliance_router
from app.api.v1.routers.loa import router as loa_router
from app.api.v1.routers.admin_config import router as admin_config_router
from app.api.v1.routers.scale_features import router as scale_features_router
from app.api.v1.routers.position import router as position_router
from app.api.v1.routers.compensation_planning import router as compensation_planning_router
from app.api.v1.routers.succession import router as succession_router
from app.api.v1.routers.lms import router as lms_router
from app.api.v1.routers.benefits_open_enrollment import router as benefits_open_enrollment_router

# Register REST Routers
app.include_router(health_router, prefix="/api/v1")
app.include_router(core_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(hr_ops_router, prefix="/api/v1")
app.include_router(talent_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(travel_router, prefix="/api/v1")
app.include_router(expenses_router, prefix="/api/v1")
app.include_router(payroll_router, prefix="/api/v1")
app.include_router(recruiting_router, prefix="/api/v1")
app.include_router(onboarding_router, prefix="/api/v1")
app.include_router(offboarding_router, prefix="/api/v1")
app.include_router(performance_router, prefix="/api/v1")
app.include_router(health_safety_router, prefix="/api/v1")
app.include_router(employee_relations_router, prefix="/api/v1")
app.include_router(compliance_router, prefix="/api/v1")
app.include_router(analytics_engagement_router, prefix="/api/v1")
app.include_router(extensions_router, prefix="/api/v1")
app.include_router(compliance_pack_router, prefix="/api/v1")
app.include_router(talent_compliance_router, prefix="/api/v1")
app.include_router(loa_router, prefix="/api/v1")
app.include_router(admin_config_router, prefix="/api/v1")
app.include_router(scale_features_router, prefix="/api/v1")
app.include_router(position_router, prefix="/api/v1")
app.include_router(compensation_planning_router, prefix="/api/v1")
app.include_router(succession_router, prefix="/api/v1")
app.include_router(lms_router, prefix="/api/v1")
app.include_router(benefits_open_enrollment_router, prefix="/api/v1")
app.include_router(system_router, prefix="/api/v1")
app.include_router(example_router, prefix="/api/v1")

@app.get("/", tags=["Root"])
async def root():
    """Service health and identification endpoint."""
    return {
        "status": "healthy",
        "service": "Eerly HR Standalone ERP",
        "api_version": "v1.0.0"
    }
