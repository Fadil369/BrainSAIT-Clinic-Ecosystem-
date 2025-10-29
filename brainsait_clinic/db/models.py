"""
BRAINSAIT Database Models: Patient, Prescription, Observation, Lab Orders (FHIR R4 aligned).
All models are HIPAA audit-compliant with soft deletes.
"""
from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, ForeignKey, Index, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
from enum import Enum

from brainsait_clinic.db.base import Base, AuditMixin, generate_uuid


class PrescriptionStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DISPENSED = "dispensed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ObservationStatus(str, Enum):
    PRELIMINARY = "preliminary"
    FINAL = "final"
    AMENDED = "amended"
    CANCELLED = "cancelled"


# ==================== PATIENT MODEL ====================

class PatientModel(Base, AuditMixin):
    """
    BRAINSAIT: FHIR Patient resource (simplified).
    Stores patient demographics, contact info, insurance.
    PHI encrypted at database level.
    """
    __tablename__ = "patients"
    __table_args__ = (
        Index('idx_patient_name', 'name'),
        Index('idx_patient_gender', 'gender'),
    )
    
    id = Column(String, primary_key=True, default=generate_uuid)
    fhir_id = Column(String, unique=True, nullable=False)  # FHIR patient ID
    
    # Demographics
    name = Column(String, nullable=False, index=True)
    gender = Column(String)  # "male", "female", "other", "unknown"
    birth_date = Column(DateTime)  # ISO format YYYY-MM-DD
    age = Column(Integer)
    
    # Contact & Address
    phone = Column(String)  # Encrypted
    email = Column(String)  # Encrypted
    address = Column(String)  # Encrypted
    city = Column(String)
    country = Column(String, default="SA")  # Saudi Arabia default
    
    # Insurance & Registration
    insurance_id = Column(String, unique=True)
    nphies_id = Column(String, unique=True)  # Saudi health system ID
    registration_date = Column(DateTime, default=datetime.utcnow)
    
    # Medical History
    allergies = Column(JSON, default={})  # {"allergy": "severity"}
    past_medications = Column(JSON, default=[])
    chronic_conditions = Column(JSON, default=[])  # SNOMED-CT codes
    
    # Relationships
    prescriptions = relationship("PrescriptionModel", back_populates="patient")
    observations = relationship("ObservationModel", back_populates="patient")
    lab_orders = relationship("LabOrderModel", back_populates="patient")
    
    def __repr__(self):
        return f"<Patient {self.fhir_id}: {self.name}>"


# ==================== PRESCRIPTION MODEL ====================

class PrescriptionModel(Base, AuditMixin):
    """
    BRAINSAIT: FHIR MedicationRequest resource.
    Prescriptions created by doctors, verified by pharmacists, dispensed by pharmacy.
    """
    __tablename__ = "prescriptions"
    __table_args__ = (
        Index('idx_prescription_patient', 'patient_id'),
        Index('idx_prescription_status', 'status'),
        Index('idx_prescription_created_at', 'created_at'),
    )
    
    id = Column(String, primary_key=True, default=generate_uuid)
    fhir_id = Column(String, unique=True, nullable=False)  # FHIR MedicationRequest ID
    
    # Prescription Details
    patient_id = Column(String, ForeignKey('patients.id'), nullable=False)
    medication_code = Column(String, nullable=False)  # SNOMED-CT code
    medication_name = Column(String)
    dosage = Column(String)  # e.g., "100mg"
    frequency = Column(String)  # e.g., "twice daily"
    route = Column(String)  # e.g., "oral", "IV", "IM"
    duration_days = Column(Integer)
    
    # Status & Workflow
    status = Column(String, default=PrescriptionStatus.PENDING.value, index=True)
    
    # Prescriber & Verification
    prescribed_by = Column(String, nullable=False)  # Doctor ID
    verified_by = Column(String)  # Pharmacist ID
    verified_at = Column(DateTime)
    
    # Dispensation
    dispensed_by = Column(String)  # Pharmacy tech ID
    dispensed_at = Column(DateTime)
    lot_number = Column(String)
    expiry_date = Column(DateTime)
    
    # Notes & Contraindications
    notes = Column(String)
    contraindication_alerts = Column(JSON, default=[])
    
    # Relationships
    patient = relationship("PatientModel", back_populates="prescriptions")
    
    def __repr__(self):
        return f"<Prescription {self.fhir_id}: {self.medication_name}>"


# ==================== OBSERVATION MODEL (Vitals/Lab Results) ====================

class ObservationModel(Base, AuditMixin):
    """
    BRAINSAIT: FHIR Observation resource.
    Stores vitals (BP, temperature, glucose) and lab results (CBC, glucose, etc.).
    """
    __tablename__ = "observations"
    __table_args__ = (
        Index('idx_observation_patient', 'patient_id'),
        Index('idx_observation_code', 'observation_code'),
        Index('idx_observation_timestamp', 'observation_timestamp'),
    )
    
    id = Column(String, primary_key=True, default=generate_uuid)
    fhir_id = Column(String, unique=True, nullable=False)  # FHIR Observation ID
    
    # Observation Details
    patient_id = Column(String, ForeignKey('patients.id'), nullable=False)
    observation_code = Column(String, nullable=False)  # LOINC code (e.g., "2345-7" for glucose)
    observation_type = Column(String)  # "vital", "lab", "imaging"
    observation_name = Column(String)  # e.g., "Blood Glucose"
    
    # Value & Unit
    value = Column(Float)
    unit = Column(String)  # e.g., "mg/dL", "mmol/L", "bpm"
    reference_range_low = Column(Float)
    reference_range_high = Column(Float)
    
    # Status & Interpretation
    status = Column(String, default=ObservationStatus.PRELIMINARY.value)
    interpretation = Column(String)  # "normal", "high", "low", "critical"
    
    # Recording Info
    recorded_by = Column(String)  # Nurse/Lab tech ID
    observation_timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Additional Details
    notes = Column(String)
    device = Column(String)  # e.g., "thermometer", "glucometer"
    
    # Relationships
    patient = relationship("PatientModel", back_populates="observations")
    
    def __repr__(self):
        return f"<Observation {self.observation_name}: {self.value} {self.unit}>"


# ==================== LAB ORDER MODEL ====================

class LabOrderModel(Base, AuditMixin):
    """
    BRAINSAIT: FHIR ServiceRequest resource (lab orders).
    Tracks lab tests ordered by doctors, processed by lab techs.
    """
    __tablename__ = "lab_orders"
    __table_args__ = (
        Index('idx_lab_order_patient', 'patient_id'),
        Index('idx_lab_order_status', 'status'),
    )
    
    id = Column(String, primary_key=True, default=generate_uuid)
    fhir_id = Column(String, unique=True, nullable=False)
    
    # Order Details
    patient_id = Column(String, ForeignKey('patients.id'), nullable=False)
    test_codes = Column(JSON)  # List of LOINC codes
    test_names = Column(JSON)  # List of test names
    
    # Order Workflow
    ordered_by = Column(String, nullable=False)  # Doctor ID
    ordered_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="pending")  # "pending", "in_progress", "completed"
    
    # Processing
    processed_by = Column(String)  # Lab tech ID
    processed_at = Column(DateTime)
    barcode = Column(String, unique=True)
    
    # Results
    results = Column(JSON, default={})  # {test_name: {value, unit, status}}
    report_link = Column(String)
    reviewed_by = Column(String)  # Doctor reviewing results
    
    # Notes
    notes = Column(String)
    priority = Column(String, default="routine")  # "routine", "stat"
    
    # Relationships
    patient = relationship("PatientModel", back_populates="lab_orders")
    
    def __repr__(self):
        return f"<LabOrder {self.fhir_id}: {len(self.test_codes)} tests>"


# ==================== AUDIT LOG MODEL (HIPAA 7-YEAR RETENTION) ====================

class AuditLog(Base):
    """
    BRAINSAIT: HIPAA-compliant audit log (7-year retention).
    Every read/write/delete is logged for compliance & breach investigation.
    """
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index('idx_audit_timestamp', 'timestamp'),
        Index('idx_audit_user_id', 'user_id'),
        Index('idx_audit_resource_id', 'resource_id'),
        Index('idx_audit_event_type', 'event_type'),
    )
    
    id = Column(String, primary_key=True, default=generate_uuid)
    
    # Event Info
    timestamp = Column(DateTime, index=True, default=datetime.utcnow)
    event_type = Column(String, index=True)  # "patient_view", "prescription_create", etc.
    
    # User Info (for breach investigation)
    user_id = Column(String, index=True, nullable=False)
    user_role = Column(String)
    ip_address = Column(String)
    
    # Resource Info
    resource_type = Column(String)  # "Patient", "Prescription", "Observation"
    resource_id = Column(String, index=True)
    
    # Action & Details
    action = Column(String)  # "create", "read", "update", "delete"
    success = Column(Boolean, default=True)
    error_message = Column(String)
    
    # Metadata
    details = Column(JSON)  # Additional context
    
    def __repr__(self):
        return f"<AuditLog {self.event_type} by {self.user_id} on {self.resource_type}>"
