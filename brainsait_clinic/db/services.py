"""
BRAINSAIT Service Layer: CRUD operations for Patient, Prescription, Observation, LabOrder.

This layer provides:
- Type-safe database operations
- Business logic encapsulation
- HIPAA audit integration
- Transaction management
"""
from typing import List, Optional
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import or_

from brainsait_clinic.db.models import (
    PatientModel,
    PrescriptionModel,
    ObservationModel,
    LabOrderModel,
    PrescriptionStatus,
    ObservationStatus,
)


# ==================== PATIENT SERVICE ====================

class PatientService:
    """CRUD operations for patients."""
    
    @staticmethod
    def create_patient(
        session: Session,
        fhir_id: str,
        name: str,
        gender: str,
        birth_date: datetime,
        age: int,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        address: Optional[str] = None,
        city: Optional[str] = None,
        country: str = "SA",
        insurance_id: Optional[str] = None,
        nphies_id: Optional[str] = None,
        created_by: Optional[str] = None,
    ) -> PatientModel:
        """Create a new patient record."""
        patient = PatientModel(
            fhir_id=fhir_id,
            name=name,
            gender=gender,
            birth_date=birth_date,
            age=age,
            phone=phone,
            email=email,
            address=address,
            city=city,
            country=country,
            insurance_id=insurance_id,
            nphies_id=nphies_id,
            registration_date=datetime.utcnow(),
            created_by=created_by,
        )
        session.add(patient)
        session.flush()
        return patient
    
    @staticmethod
    def get_patient_by_id(session: Session, patient_id: str) -> Optional[PatientModel]:
        """Get patient by primary key ID."""
        return session.query(PatientModel).filter(
            PatientModel.id == patient_id,
            PatientModel.is_deleted == False
        ).first()
    
    @staticmethod
    def get_patient_by_fhir_id(session: Session, fhir_id: str) -> Optional[PatientModel]:
        """Get patient by FHIR ID."""
        return session.query(PatientModel).filter(
            PatientModel.fhir_id == fhir_id,
            PatientModel.is_deleted == False
        ).first()
    
    @staticmethod
    def list_patients(
        session: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None
    ) -> List[PatientModel]:
        """List patients with pagination and optional search."""
        query = session.query(PatientModel).filter(PatientModel.is_deleted == False)
        
        if search:
            query = query.filter(
                or_(
                    PatientModel.name.ilike(f"%{search}%"),
                    PatientModel.fhir_id.ilike(f"%{search}%"),
                    PatientModel.nphies_id.ilike(f"%{search}%")
                )
            )
        
        return query.offset(skip).limit(limit).all()
    
    @staticmethod
    def update_patient(
        session: Session,
        patient_id: str,
        updated_by: str,
        **kwargs
    ) -> Optional[PatientModel]:
        """Update patient fields."""
        patient = PatientService.get_patient_by_id(session, patient_id)
        if not patient:
            return None
        
        for key, value in kwargs.items():
            if hasattr(patient, key) and value is not None:
                setattr(patient, key, value)
        
        patient.updated_by = updated_by
        patient.updated_at = datetime.utcnow()
        session.flush()
        return patient
    
    @staticmethod
    def soft_delete_patient(session: Session, patient_id: str, deleted_by: str) -> bool:
        """Soft delete a patient (HIPAA retention)."""
        patient = PatientService.get_patient_by_id(session, patient_id)
        if not patient:
            return False
        
        patient.is_deleted = True
        patient.updated_by = deleted_by
        patient.updated_at = datetime.utcnow()
        session.flush()
        return True


# ==================== PRESCRIPTION SERVICE ====================

class PrescriptionService:
    """CRUD operations for prescriptions."""
    
    @staticmethod
    def create_prescription(
        session: Session,
        fhir_id: str,
        patient_id: str,
        medication_code: str,
        medication_name: str,
        dosage: str,
        frequency: str,
        duration_days: int,
        route: str = "oral",
        prescribed_by: str = None,
        notes: Optional[str] = None,
        created_by: Optional[str] = None,
    ) -> PrescriptionModel:
        """Create a new prescription."""
        prescription = PrescriptionModel(
            fhir_id=fhir_id,
            patient_id=patient_id,
            medication_code=medication_code,
            medication_name=medication_name,
            dosage=dosage,
            frequency=frequency,
            duration_days=duration_days,
            route=route,
            prescribed_by=prescribed_by,
            notes=notes,
            status=PrescriptionStatus.PENDING.value,
            created_by=created_by,
        )
        session.add(prescription)
        session.flush()
        return prescription
    
    @staticmethod
    def get_prescription_by_id(session: Session, prescription_id: str) -> Optional[PrescriptionModel]:
        """Get prescription by ID."""
        return session.query(PrescriptionModel).filter(
            PrescriptionModel.id == prescription_id,
            PrescriptionModel.is_deleted == False
        ).first()
    
    @staticmethod
    def list_prescriptions_by_patient(
        session: Session,
        patient_id: str,
        status: Optional[str] = None
    ) -> List[PrescriptionModel]:
        """List prescriptions for a patient."""
        query = session.query(PrescriptionModel).filter(
            PrescriptionModel.patient_id == patient_id,
            PrescriptionModel.is_deleted == False
        )
        
        if status:
            query = query.filter(PrescriptionModel.status == status)
        
        return query.order_by(PrescriptionModel.created_at.desc()).all()
    
    @staticmethod
    def update_prescription_status(
        session: Session,
        prescription_id: str,
        new_status: str,
        updated_by: str,
        verified_by: Optional[str] = None,
        dispensed_by: Optional[str] = None
    ) -> Optional[PrescriptionModel]:
        """Update prescription status with workflow tracking."""
        prescription = PrescriptionService.get_prescription_by_id(session, prescription_id)
        if not prescription:
            return None
        
        prescription.status = new_status
        prescription.updated_by = updated_by
        prescription.updated_at = datetime.utcnow()
        
        if new_status == PrescriptionStatus.APPROVED.value and verified_by:
            prescription.verified_by = verified_by
            prescription.verified_at = datetime.utcnow()
        
        if new_status == PrescriptionStatus.DISPENSED.value and dispensed_by:
            prescription.dispensed_by = dispensed_by
            prescription.dispensed_at = datetime.utcnow()
        
        session.flush()
        return prescription


# ==================== OBSERVATION SERVICE ====================

class ObservationService:
    """CRUD operations for observations (vitals/labs)."""
    
    @staticmethod
    def create_observation(
        session: Session,
        fhir_id: str,
        patient_id: str,
        observation_code: str,
        observation_type: str,
        observation_name: str,
        value: float,
        unit: str,
        recorded_by: str,
        reference_range_low: Optional[float] = None,
        reference_range_high: Optional[float] = None,
        interpretation: Optional[str] = None,
        notes: Optional[str] = None,
        created_by: Optional[str] = None,
    ) -> ObservationModel:
        """Create a new observation."""
        observation = ObservationModel(
            fhir_id=fhir_id,
            patient_id=patient_id,
            observation_code=observation_code,
            observation_type=observation_type,
            observation_name=observation_name,
            value=value,
            unit=unit,
            reference_range_low=reference_range_low,
            reference_range_high=reference_range_high,
            interpretation=interpretation,
            recorded_by=recorded_by,
            observation_timestamp=datetime.utcnow(),
            notes=notes,
            status=ObservationStatus.PRELIMINARY.value,
            created_by=created_by,
        )
        session.add(observation)
        session.flush()
        return observation
    
    @staticmethod
    def get_observation_by_id(session: Session, observation_id: str) -> Optional[ObservationModel]:
        """Get observation by ID."""
        return session.query(ObservationModel).filter(
            ObservationModel.id == observation_id,
            ObservationModel.is_deleted == False
        ).first()
    
    @staticmethod
    def list_observations_by_patient(
        session: Session,
        patient_id: str,
        observation_type: Optional[str] = None,
        limit: int = 50
    ) -> List[ObservationModel]:
        """List observations for a patient."""
        query = session.query(ObservationModel).filter(
            ObservationModel.patient_id == patient_id,
            ObservationModel.is_deleted == False
        )
        
        if observation_type:
            query = query.filter(ObservationModel.observation_type == observation_type)
        
        return query.order_by(ObservationModel.observation_timestamp.desc()).limit(limit).all()


# ==================== LAB ORDER SERVICE ====================

class LabOrderService:
    """CRUD operations for lab orders."""
    
    @staticmethod
    def create_lab_order(
        session: Session,
        fhir_id: str,
        patient_id: str,
        test_codes: List[str],
        test_names: List[str],
        ordered_by: str,
        priority: str = "routine",
        notes: Optional[str] = None,
        created_by: Optional[str] = None,
    ) -> LabOrderModel:
        """Create a new lab order."""
        lab_order = LabOrderModel(
            fhir_id=fhir_id,
            patient_id=patient_id,
            test_codes=test_codes,
            test_names=test_names,
            ordered_by=ordered_by,
            priority=priority,
            notes=notes,
            status="pending",
            created_by=created_by,
        )
        session.add(lab_order)
        session.flush()
        return lab_order
    
    @staticmethod
    def get_lab_order_by_id(session: Session, lab_order_id: str) -> Optional[LabOrderModel]:
        """Get lab order by ID."""
        return session.query(LabOrderModel).filter(
            LabOrderModel.id == lab_order_id,
            LabOrderModel.is_deleted == False
        ).first()
    
    @staticmethod
    def list_lab_orders_by_patient(
        session: Session,
        patient_id: str,
        status: Optional[str] = None
    ) -> List[LabOrderModel]:
        """List lab orders for a patient."""
        query = session.query(LabOrderModel).filter(
            LabOrderModel.patient_id == patient_id,
            LabOrderModel.is_deleted == False
        )
        
        if status:
            query = query.filter(LabOrderModel.status == status)
        
        return query.order_by(LabOrderModel.ordered_at.desc()).all()
    
    @staticmethod
    def update_lab_order_status(
        session: Session,
        lab_order_id: str,
        new_status: str,
        updated_by: str,
        results: Optional[dict] = None,
        processed_by: Optional[str] = None
    ) -> Optional[LabOrderModel]:
        """Update lab order status with results."""
        lab_order = LabOrderService.get_lab_order_by_id(session, lab_order_id)
        if not lab_order:
            return None
        
        lab_order.status = new_status
        lab_order.updated_by = updated_by
        lab_order.updated_at = datetime.utcnow()
        
        if results:
            lab_order.results = results
        
        if new_status == "completed" and processed_by:
            lab_order.processed_by = processed_by
            lab_order.processed_at = datetime.utcnow()
        
        session.flush()
        return lab_order
