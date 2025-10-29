"""BRAINSAIT FastAPI - Prescription CRUD endpoints"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from brainsait_clinic.db.models import PrescriptionModel, PatientModel
from brainsait_clinic.models.medication_request import MedicationRequest

router = APIRouter(prefix="/prescriptions", tags=["prescriptions"])


@router.get("/", response_model=List[MedicationRequest])
async def list_prescriptions(
    patient_id: str = None,
    status: str = None,
    session: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
):
    """List prescriptions with optional filters."""
    query = session.query(PrescriptionModel).filter_by(is_deleted=False)
    
    if patient_id:
        query = query.filter_by(patient_id=patient_id)
    if status:
        query = query.filter_by(status=status)
    
    prescriptions = query.offset(skip).limit(limit).all()
    return prescriptions


@router.get("/{prescription_id}", response_model=MedicationRequest)
async def get_prescription(
    prescription_id: str,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    """Get prescription details."""
    prescription = session.query(PrescriptionModel).filter_by(
        id=prescription_id,
        is_deleted=False
    ).first()
    
    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")
    
    # Audit
    if audit_logger:
        audit_logger.log_event(
            event_type="prescription_view",
            user_id=user_id,
            user_role="doctor",
            resource_type="Prescription",
            resource_id=prescription_id,
            action="read",
            success=True,
        )
    
    return prescription


@router.post("/", response_model=MedicationRequest, status_code=201)
async def create_prescription(
    rx_data: MedicationRequest,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
    doctor_agent = Depends(get_doctor_linc),
):
    """Create prescription using DoctorLinc agent."""
    # Verify patient exists
    patient = session.query(PatientModel).filter_by(
        id=rx_data.patient_id,
        is_deleted=False
    ).first()
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    # Use DoctorLinc agent to create prescription
    prescription = doctor_agent.create_prescription(
        session=session,
        patient_id=rx_data.patient_id,
        medication_code=rx_data.medication_code,
        medication_name=rx_data.medication_name or "Unknown",
        dosage=rx_data.dosage or "N/A",
        frequency=rx_data.frequency or "N/A",
        duration_days=rx_data.duration_days or 30,
        route=rx_data.route or "oral",
        notes=rx_data.notes,
        user_id=user_id,
    )
    
    return prescription


@router.put("/{prescription_id}/approve", response_model=MedicationRequest)
async def approve_prescription(
    prescription_id: str,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
    pharma_agent = Depends(get_pharma_linc),
):
    """Approve prescription (pharmacist only)."""
    result = pharma_agent.verify_prescription(
        session=session,
        prescription_id=prescription_id,
        user_id=user_id,
    )
    
    if result["status"] != "approved":
        raise HTTPException(
            status_code=400,
            detail=f"Prescription verification failed: {result}"
        )
    
    prescription = session.query(PrescriptionModel).filter_by(
        id=prescription_id
    ).first()
    
    return prescription


@router.put("/{prescription_id}/dispense", response_model=MedicationRequest, status_code=200)
async def dispense_prescription(
    prescription_id: str,
    lot_number: str,
    expiry_date: str,
    quantity: int = 1,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
    pharma_agent = Depends(get_pharma_linc),
):
    """Dispense prescription (pharmacy tech)."""
    result = pharma_agent.dispense_medication(
        session=session,
        prescription_id=prescription_id,
        lot_number=lot_number,
        expiry_date=expiry_date,
        quantity=quantity,
        user_id=user_id,
    )
    
    prescription = session.query(PrescriptionModel).filter_by(
        id=prescription_id
    ).first()
    
    return prescription


# ==================== DEPENDENCIES ====================

def get_db():
    pass


def get_user_id() -> str:
    return "user-123"


def get_doctor_linc():
    # TODO: Inject DoctorLinc agent from app
    pass


def get_pharma_linc():
    # TODO: Inject PharmaLinc agent from app
    pass


audit_logger = None
