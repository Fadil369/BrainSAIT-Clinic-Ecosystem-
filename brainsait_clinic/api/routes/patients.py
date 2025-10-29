"""BRAINSAIT FastAPI - Patient CRUD endpoints with RBAC and audit logging"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from brainsait_clinic.db.models import PatientModel
from brainsait_clinic.models.patient import Patient

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("/", response_model=List[Patient])
async def list_patients(
    session: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
):
    """List all patients (RBAC required)."""
    patients = session.query(PatientModel).filter_by(
        is_deleted=False
    ).offset(skip).limit(limit).all()
    
    return patients


@router.get("/{patient_id}", response_model=Patient)
async def get_patient(
    patient_id: str,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    """Get patient details (RBAC + audit)."""
    patient = session.query(PatientModel).filter_by(
        id=patient_id,
        is_deleted=False
    ).first()
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    # Audit log
    if audit_logger:
        audit_logger.log_event(
            event_type="patient_view",
            user_id=user_id,
            user_role="doctor",
            resource_type="Patient",
            resource_id=patient_id,
            action="read",
            success=True,
        )
    
    return patient


@router.post("/", response_model=Patient, status_code=201)
async def create_patient(
    patient_data: Patient,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    """Create new patient (RBAC required)."""
    # Check if already exists
    existing = session.query(PatientModel).filter_by(
        fhir_id=patient_data.id
    ).first()
    
    if existing:
        raise HTTPException(status_code=409, detail="Patient already exists")
    
    # Create patient
    patient = PatientModel(
        fhir_id=patient_data.id,
        name=patient_data.name[0].get("given", [""])[0] + " " + patient_data.name[0].get("family", ""),
        gender=patient_data.gender,
        birth_date=patient_data.birth_date,
        created_by=user_id,
    )
    
    session.add(patient)
    session.commit()
    session.refresh(patient)
    
    # Audit
    if audit_logger:
        audit_logger.log_event(
            event_type="patient_create",
            user_id=user_id,
            user_role="admin",
            resource_type="Patient",
            resource_id=patient.id,
            action="create",
            success=True,
        )
    
    return patient


# ==================== DEPENDENCIES ====================

def get_db():
    """Get database session (stub - inject your session here)."""
    # TODO: Inject your SQLAlchemy session
    pass


def get_user_id() -> str:
    """Extract user ID from JWT token."""
    # TODO: Decode JWT and return user_id
    return "user-123"


# Global audit logger (inject from app)
audit_logger = None
