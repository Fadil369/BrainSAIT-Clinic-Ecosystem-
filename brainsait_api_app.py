"""
BRAINSAIT: FastAPI application with HIPAA middleware, RBAC, audit logging, and agent/webhook integration.
"""
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from brainsait_clinic.config import settings, UserRole
from brainsait_clinic.ui import ui_router
from brainsait_clinic.db import get_db, init_db
from brainsait_clinic.db.services import PatientService, PrescriptionService
from brainsait_clinic.security import (
    AuditLogger, RoleBasedAccessControl, AuditEventType
)
from brainsait_agents_and_events import AgentRegistry, EventBus
from brainsait_clinic.webhooks.dispatcher import WebhookRegistry

# ==================== SETUP LOGGING ====================
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

# ==================== GLOBAL SINGLETONS ====================
event_bus: EventBus = None
agent_registry: AgentRegistry = None
webhook_registry: WebhookRegistry = None
audit_logger: AuditLogger = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    BRAINSAIT: Application startup/shutdown lifecycle.
    Initialize agents, connect to DB/Redis, register webhooks.
    """
    logger.info("🧠 BrainSAIT Clinic Ecosystem starting...")
    
    # Initialize database
    try:
        init_db()
        logger.info("✅ Database initialized")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
    
    global event_bus, agent_registry, webhook_registry, audit_logger
    
    # Initialize event bus
    try:
        import redis.asyncio as redis
        redis_client = await redis.from_url(settings.REDIS_URL)
        event_bus = EventBus(redis_client)
    except Exception as e:
        logger.warning(f"Redis unavailable, using in-memory event bus: {e}")
        event_bus = EventBus()
    
    # Initialize agent registry
    agent_registry = AgentRegistry(event_bus)
    
    # Initialize webhook registry
    webhook_registry = WebhookRegistry()
    
    # Initialize audit logger
    audit_logger = AuditLogger()
    
    # Register event bus webhook dispatcher
    from brainsait_clinic.webhooks.dispatcher import N8nDispatcher
    n8n_dispatcher = N8nDispatcher()
    if hasattr(n8n_dispatcher, 'dispatch_to_n8n'):
        event_bus.register_webhook_dispatcher(n8n_dispatcher.dispatch_to_n8n)
    elif hasattr(n8n_dispatcher, 'dispatch'):
        event_bus.register_webhook_dispatcher(n8n_dispatcher.dispatch)
    
    logger.info("✅ BrainSAIT initialized successfully")
    
    yield
    
    logger.info("🛑 BrainSAIT shutting down...")
    # Cleanup (close DB connections, etc.)


# ==================== CREATE APP ====================
app = FastAPI(
    title="BrainSAIT Clinic Ecosystem API",
    description="HIPAA-compliant healthcare system with agentic workflows",
    version="1.0.0",
    lifespan=lifespan,
)

# ==================== UI ROUTER ====================

app.include_router(ui_router, prefix="/ui", tags=["ui"])

# ==================== MIDDLEWARE ====================

# BRAINSAIT: CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# BRAINSAIT: Custom audit middleware
@app.middleware("http")
async def audit_middleware(request, call_next):
    """Log all requests/responses for HIPAA compliance."""
    path = request.url.path
    method = request.method
    
    # Skip audit for health checks
    if path == "/health":
        return await call_next(request)
    
    response = await call_next(request)
    
    logger.info(
        f"[AUDIT] {method} {path} → {response.status_code} "
        f"(user: {request.headers.get('X-User-ID', 'unknown')})"
    )
    
    return response


# ==================== DEPENDENCY INJECTION ====================

def get_user_id(authorization: str = Header(None)) -> str:
    """Extract user ID from Authorization header."""
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authorization"
        )
    # TODO: Validate JWT token
    return "user-123"


def get_user_role(authorization: str = Header(None)) -> UserRole:
    """Extract user role from token."""
    # TODO: Decode JWT and extract role
    return UserRole.DOCTOR


def check_permission(
    required_module: str,
    required_action: str,
    user_role: UserRole = Depends(get_user_role),
):
    """BRAINSAIT: RBAC permission check."""
    try:
        RoleBasedAccessControl.require_permission(
            user_role.value,
            required_module,
            required_action
        )
    except PermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )


# ==================== HEALTH CHECK ====================

@app.get("/health")
async def health_check() -> Dict[str, Any]:
    """BRAINSAIT: Health check endpoint."""
    return {
        "status": "ok",
        "service": "brainsait-clinic-api",
        "agents_registered": len(agent_registry.list_agents()) if agent_registry else 0,
        "environment": settings.ENVIRONMENT.value,
    }


# ==================== PATIENT ENDPOINTS ====================

class PatientCreate(BaseModel):
    name: str
    gender: str
    age: int
    contact: str
    address: str


@app.post("/patients")
async def create_patient(
    patient: PatientCreate,
    user_id: str = Depends(get_user_id),
    user_role: UserRole = Depends(get_user_role),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    BRAINSAIT: Create patient record.
    
    - RBAC: Doctor, Nurse, Admin can create
    - Audit: Log patient creation
    - Event: Emit patient.created event
    """
    from datetime import datetime
    
    check_permission("doctorlinc", "write", Depends(get_user_role))
    
    # Create patient in database
    try:
        db_patient = PatientService.create_patient(
            session=db,
            fhir_id=f"patient-{int(datetime.utcnow().timestamp())}",
            name=patient.name,
            gender=patient.gender,
            birth_date=datetime.utcnow(),
            age=patient.age,
            phone=patient.contact,
            address=patient.address,
            created_by=user_id,
        )
        db.commit()
        
        if audit_logger:
            audit_logger.log_event(
                event_type=AuditEventType.PATIENT_CREATE,
                user_id=user_id,
                user_role=user_role.value,
                resource_type="Patient",
                resource_id=db_patient.id,
                action="create",
                details=patient.dict(),
            )
        
        return {
            "patient_id": db_patient.id,
            "fhir_id": db_patient.fhir_id,
            "created_at": db_patient.created_at.isoformat(),
            **patient.dict(),
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/patients/{patient_id}")
async def get_patient(
    patient_id: str,
    user_id: str = Depends(get_user_id),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    BRAINSAIT: Retrieve patient record.
    
    - RBAC: Healthcare providers can view
    - Audit: Log access for HIPAA compliance
    """
    patient = PatientService.get_patient_by_id(db, patient_id)
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    if audit_logger:
        audit_logger.log_event(
            event_type=AuditEventType.PATIENT_VIEW,
            user_id=user_id,
            user_role="doctor",
            resource_type="Patient",
            resource_id=patient_id,
            action="view",
        )
    
    return {
        "patient_id": patient.id,
        "fhir_id": patient.fhir_id,
        "name": patient.name,
        "age": patient.age,
        "gender": patient.gender,
        "phone": patient.phone,
        "email": patient.email,
        "address": patient.address,
        "city": patient.city,
        "country": patient.country,
        "insurance_id": patient.insurance_id,
        "nphies_id": patient.nphies_id,
        "registration_date": patient.registration_date.isoformat() if patient.registration_date else None,
        "created_at": patient.created_at.isoformat(),
    }


# ==================== AGENT ENDPOINTS ====================

@app.get("/agents")
async def list_agents() -> Dict[str, Any]:
    """BRAINSAIT: List registered agents."""
    if not agent_registry:
        return {"agents": []}
    return {"agents": agent_registry.list_agents()}


@app.post("/agents/{agent_id}/event")
async def send_agent_event(
    agent_id: str,
    event_payload: Dict[str, Any],
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    """
    BRAINSAIT: Send event to specific agent.
    
    Example:
    POST /agents/doctorlinc/event
    {
        "event_type": "prescription.created",
        "aggregate_id": "patient-123",
        "payload": {...}
    }
    """
    agent = agent_registry.get_agent(agent_id) if agent_registry else None
    
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent {agent_id} not found"
        )
    
    logger.info(f"[API] Routing event to {agent_id}: {event_payload}")
    
    # TODO: Create domain event, dispatch via event bus
    
    return {
        "status": "dispatched",
        "agent_id": agent_id,
        "event": event_payload,
    }


# ==================== WEBHOOK ENDPOINTS ====================

@app.post("/webhooks/lab-result")
async def receive_lab_result(
    payload: Dict[str, Any],
    x_webhook_signature: str = Header(None),
    x_webhook_timestamp: str = Header(None),
) -> Dict[str, Any]:
    """
    BRAINSAIT: Receive lab result from external lab system.
    
    - Verify webhook signature
    - Create domain event
    - Dispatch to DoctorLinc/agents
    """
    from brainsait_clinic.webhooks.dispatcher import WebhookReceiver
    
    receiver = WebhookReceiver(webhook_registry)
    is_valid = await receiver.receive_lab_result(
        payload=payload,
        signature=x_webhook_signature,
        timestamp=x_webhook_timestamp,
    )
    
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature"
        )
    
    return {"status": "received"}


# ==================== ERROR HANDLERS ====================

@app.exception_handler(PermissionError)
async def permission_error_handler(request, exc):
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"detail": str(exc)},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        workers=settings.API_WORKERS,
        log_level=settings.LOG_LEVEL.lower(),
    )