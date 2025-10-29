"""
BrainSAIT Clinic - Integration Tests

Tests for database layer, API endpoints, and UI.
"""
import pytest
from datetime import datetime
from sqlalchemy.orm import Session

from brainsait_clinic.db import (
    init_db,
    drop_db,
    get_db_session,
    PatientModel,
    PrescriptionModel,
    ObservationModel,
)
from brainsait_clinic.db.services import (
    PatientService,
    PrescriptionService,
    ObservationService,
)


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database for each test."""
    init_db()
    with get_db_session() as session:
        yield session
    drop_db()


def test_create_patient(db_session: Session):
    """Test patient creation."""
    patient = PatientService.create_patient(
        session=db_session,
        fhir_id="test-patient-001",
        name="John Doe",
        gender="M",
        birth_date=datetime(1980, 1, 1),
        age=44,
        phone="+966-123-4567",
        email="john@example.com",
        address="123 Main St",
        city="Riyadh",
        country="SA",
        created_by="test-user",
    )
    
    assert patient.id is not None
    assert patient.name == "John Doe"
    assert patient.fhir_id == "test-patient-001"
    assert patient.is_deleted == False


def test_list_patients(db_session: Session):
    """Test patient listing."""
    # Create multiple patients
    for i in range(5):
        PatientService.create_patient(
            session=db_session,
            fhir_id=f"test-patient-{i:03d}",
            name=f"Patient {i}",
            gender="M" if i % 2 == 0 else "F",
            birth_date=datetime(1980 + i, 1, 1),
            age=44 - i,
            created_by="test-user",
        )
    
    patients = PatientService.list_patients(db_session, skip=0, limit=10)
    assert len(patients) == 5


def test_create_prescription(db_session: Session):
    """Test prescription creation."""
    # First create a patient
    patient = PatientService.create_patient(
        session=db_session,
        fhir_id="test-patient-rx",
        name="Jane Doe",
        gender="F",
        birth_date=datetime(1990, 5, 15),
        age=34,
        created_by="test-user",
    )
    
    # Create prescription
    prescription = PrescriptionService.create_prescription(
        session=db_session,
        fhir_id="test-rx-001",
        patient_id=patient.id,
        medication_code="123456",
        medication_name="Amoxicillin",
        dosage="500mg",
        frequency="3x daily",
        duration_days=7,
        route="oral",
        prescribed_by="dr-smith",
        created_by="test-user",
    )
    
    assert prescription.id is not None
    assert prescription.patient_id == patient.id
    assert prescription.medication_name == "Amoxicillin"
    assert prescription.status == "pending"


def test_create_observation(db_session: Session):
    """Test observation creation."""
    # Create patient
    patient = PatientService.create_patient(
        session=db_session,
        fhir_id="test-patient-obs",
        name="Bob Smith",
        gender="M",
        birth_date=datetime(1975, 3, 20),
        age=49,
        created_by="test-user",
    )
    
    # Create observation
    observation = ObservationService.create_observation(
        session=db_session,
        fhir_id="test-obs-001",
        patient_id=patient.id,
        observation_code="8480-6",
        observation_type="vital",
        observation_name="Systolic BP",
        value=120.0,
        unit="mmHg",
        reference_range_low=90.0,
        reference_range_high=140.0,
        recorded_by="nurse-jane",
        created_by="test-user",
    )
    
    assert observation.id is not None
    assert observation.patient_id == patient.id
    assert observation.value == 120.0
    assert observation.unit == "mmHg"


def test_soft_delete_patient(db_session: Session):
    """Test patient soft delete."""
    patient = PatientService.create_patient(
        session=db_session,
        fhir_id="test-patient-delete",
        name="Delete Me",
        gender="M",
        birth_date=datetime(1985, 7, 10),
        age=39,
        created_by="test-user",
    )
    
    patient_id = patient.id
    
    # Soft delete
    success = PatientService.soft_delete_patient(
        db_session,
        patient_id,
        deleted_by="test-admin"
    )
    assert success == True
    
    # Verify patient is soft-deleted
    deleted_patient = PatientService.get_patient_by_id(db_session, patient_id)
    assert deleted_patient is None  # Should not be returned by normal queries
    
    # Verify in database (bypass soft delete filter)
    raw_patient = db_session.query(PatientModel).filter(
        PatientModel.id == patient_id
    ).first()
    assert raw_patient is not None
    assert raw_patient.is_deleted == True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
