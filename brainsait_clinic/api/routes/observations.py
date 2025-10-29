"""BRAINSAIT FastAPI - Observation (vitals/lab) endpoints"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from brainsait_clinic.db.models import ObservationModel, PatientModel
from brainsait_clinic.models.observation import Observation

router = APIRouter(prefix="/observations", tags=["observations"])


@router.get("/", response_model=List[Observation])
async def list_observations(
    patient_id: str = None,
    observation_type: str = None,
    session: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
):
    """List observations (vitals/lab results)."""
    query = session.query(ObservationModel).filter_by(is_deleted=False)
    
    if patient_id:
        query = query.filter_by(patient_id=patient_id)
    if observation_type:
        query = query.filter_by(observation_type=observation_type)
    
    observations = query.order_by(
        ObservationModel.observation_timestamp.desc()
    ).offset(skip).limit(limit).all()
    
    return observations


@router.get("/{observation_id}", response_model=Observation)
async def get_observation(
    observation_id: str,
    session: Session = Depends(get_db),
):
    """Get observation details."""
    observation = session.query(ObservationModel).filter_by(
        id=observation_id,
        is_deleted=False
    ).first()
    
    if not observation:
        raise HTTPException(status_code=404, detail="Observation not found")
    
    return observation


@router.post("/vitals", response_model=Observation, status_code=201)
async def record_vitals(
    patient_id: str,
    vital_type: str,  # "blood_pressure_systolic", "temperature", "glucose", etc
    value: float,
    unit: str,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
    nurse_agent = Depends(get_nurse_linc),
):
    """Record vital signs (nurse only)."""
    # Verify patient exists
    patient = session.query(PatientModel).filter_by(
        id=patient_id,
        is_deleted=False
    ).first()
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    # Use NurseLinc agent to record vitals
    observation = nurse_agent.record_vitals(
        session=session,
        patient_id=patient_id,
        vital_type=vital_type,
        value=value,
        unit=unit,
        user_id=user_id,
    )
    
    return observation


@router.post("/lab-results", response_model=Observation, status_code=201)
async def submit_lab_result(
    order_id: str,
    test_code: str,
    test_name: str,
    result_value: float,
    result_unit: str,
    reference_range_low: float = None,
    reference_range_high: float = None,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
    lab_agent = Depends(get_lab_linc),
):
    """Submit lab result (lab tech only)."""
    # Use LabLinc agent to submit result
    observation = lab_agent.submit_lab_result(
        session=session,
        order_id=order_id,
        test_code=test_code,
        test_name=test_name,
        result_value=result_value,
        result_unit=result_unit,
        reference_range_low=reference_range_low,
        reference_range_high=reference_range_high,
        user_id=user_id,
    )
    
    return observation


# ==================== DEPENDENCIES ====================

def get_db():
    pass


def get_user_id() -> str:
    return "user-123"


def get_nurse_linc():
    # TODO: Inject NurseLinc agent
    pass


def get_lab_linc():
    # TODO: Inject LabLinc agent
    pass
