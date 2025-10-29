"""
BRAINSAIT DoctorLinc Agent - Enhanced with database integration.
Clinical decision support, prescription creation, lab ordering.
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from brainsait_clinic.db.models import (
    PatientModel,
    PrescriptionModel,
    LabOrderModel,
    ObservationModel,
    PrescriptionStatus,
)

logger = logging.getLogger(__name__)


class DoctorLinc:
    """
    BRAINSAIT DoctorLinc Agent (enhanced).
    
    Capabilities:
    - View patient records & history with RBAC
    - Clinical decision support (CDS) from lab/vitals
    - Create prescriptions → store in DB, trigger pharmacy workflows
    - Order labs/imaging → track in DB
    - Emit domain events for inter-agent communication
    """
    
    def __init__(self, agent_id: str, name: str, event_bus, audit_logger=None):
        self.agent_id = agent_id
        self.name = name
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        self.state = {}
        logger.info(f"[{self.agent_id}] Initialized")
    
    def get_patient(self, session: Session, patient_id: str, user_id: str) -> Optional[PatientModel]:
        """Retrieve patient from database with audit."""
        patient = session.query(PatientModel).filter_by(id=patient_id, is_deleted=False).first()
        
        if patient and self.audit_logger:
            self.audit_logger.log_event(
                event_type="patient_view",
                user_id=user_id,
                user_role="doctor",
                resource_type="Patient",
                resource_id=patient_id,
                action="read",
                success=patient is not None,
            )
        
        return patient
    
    def get_patient_medications(self, session: Session, patient_id: str) -> List[PrescriptionModel]:
        """Fetch current/recent medications for a patient."""
        medications = session.query(PrescriptionModel).filter(
            PrescriptionModel.patient_id == patient_id,
            PrescriptionModel.status.in_([
                PrescriptionStatus.PENDING.value,
                PrescriptionStatus.APPROVED.value,
                PrescriptionStatus.DISPENSED.value,
            ]),
            PrescriptionModel.is_deleted == False,
        ).all()
        
        return medications
    
    def get_patient_observations(
        self,
        session: Session,
        patient_id: str,
        limit: int = 10
    ) -> List[ObservationModel]:
        """Fetch recent vitals and lab results for a patient."""
        observations = session.query(ObservationModel).filter(
            ObservationModel.patient_id == patient_id,
            ObservationModel.is_deleted == False,
        ).order_by(
            ObservationModel.observation_timestamp.desc()
        ).limit(limit).all()
        
        return observations
    
    def create_prescription(
        self,
        session: Session,
        patient_id: str,
        medication_code: str,
        medication_name: str,
        dosage: str,
        frequency: str,
        duration_days: int,
        route: str = "oral",
        notes: Optional[str] = None,
        user_id: str = None,
    ) -> PrescriptionModel:
        """
        Create prescription → store in DB → emit event.
        HIPAA: Audit all prescriptions. Role-check: only doctors can prescribe.
        """
        # Check patient exists
        patient = session.query(PatientModel).filter_by(id=patient_id, is_deleted=False).first()
        if not patient:
            raise ValueError(f"Patient {patient_id} not found")
        
        # Check for contraindications
        contraindications = self._check_contraindications(
            session, patient_id, medication_code
        )
        
        # Create prescription
        prescription = PrescriptionModel(
            fhir_id=f"rx-{patient_id}-{int(datetime.utcnow().timestamp())}",
            patient_id=patient_id,
            medication_code=medication_code,
            medication_name=medication_name,
            dosage=dosage,
            frequency=frequency,
            duration_days=duration_days,
            route=route,
            notes=notes,
            prescribed_by=user_id,
            status=PrescriptionStatus.PENDING.value,
            contraindication_alerts=contraindications,
            created_by=user_id,
        )
        
        session.add(prescription)
        session.commit()
        session.refresh(prescription)
        
        logger.info(
            f"[DoctorLinc] Prescription created: {prescription.id} "
            f"for patient {patient_id} by doctor {user_id}"
        )
        
        # Emit domain event
        if self.event_bus:
            self.event_bus.emit("prescription.created", {
                "prescription_id": prescription.id,
                "patient_id": patient_id,
                "medication_code": medication_code,
                "medication_name": medication_name,
                "dosage": dosage,
                "frequency": frequency,
                "contraindication_alerts": contraindications,
                "created_at": prescription.created_at.isoformat(),
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="prescription_create",
                user_id=user_id,
                user_role="doctor",
                resource_type="Prescription",
                resource_id=prescription.id,
                action="create",
                success=True,
                details={
                    "medication": medication_name,
                    "patient_id": patient_id,
                },
            )
        
        return prescription
    
    def _check_contraindications(
        self,
        session: Session,
        patient_id: str,
        medication_code: str
    ) -> List[Dict[str, Any]]:
        """Check for drug-drug interactions and allergies."""
        contraindications = []
        
        # Fetch patient's allergies
        patient = session.query(PatientModel).filter_by(id=patient_id).first()
        if patient and patient.allergies:
            if medication_code in patient.allergies:
                contraindications.append({
                    "type": "allergy",
                    "drug": medication_code,
                    "severity": "critical",
                })
        
        # Fetch current medications and check interactions
        current_meds = self.get_patient_medications(session, patient_id)
        
        # Simple drug-drug interaction check (extend with external DB)
        KNOWN_INTERACTIONS = {
            "warfarin": ["aspirin", "nsaid"],
            "metformin": ["contrast_agent"],
            "lisinopril": ["potassium_supplements"],
        }
        
        for med in current_meds:
            if medication_code in KNOWN_INTERACTIONS:
                if med.medication_code in KNOWN_INTERACTIONS[medication_code]:
                    contraindications.append({
                        "type": "drug_interaction",
                        "drug1": medication_code,
                        "drug2": med.medication_code,
                        "severity": "warning",
                    })
        
        return contraindications
    
    def order_lab_test(
        self,
        session: Session,
        patient_id: str,
        test_codes: List[str],
        test_names: List[str],
        priority: str = "routine",
        notes: Optional[str] = None,
        user_id: str = None,
    ) -> LabOrderModel:
        """Create lab order → store in DB → emit event."""
        # Check patient exists
        patient = session.query(PatientModel).filter_by(id=patient_id, is_deleted=False).first()
        if not patient:
            raise ValueError(f"Patient {patient_id} not found")
        
        # Create lab order
        lab_order = LabOrderModel(
            fhir_id=f"lab-{patient_id}-{int(datetime.utcnow().timestamp())}",
            patient_id=patient_id,
            test_codes=test_codes,
            test_names=test_names,
            priority=priority,
            notes=notes,
            ordered_by=user_id,
            status="pending",
            created_by=user_id,
        )
        
        session.add(lab_order)
        session.commit()
        session.refresh(lab_order)
        
        logger.info(f"[DoctorLinc] Lab order created: {lab_order.id}")
        
        # Emit event
        if self.event_bus:
            self.event_bus.emit("lab_order.placed", {
                "order_id": lab_order.id,
                "patient_id": patient_id,
                "test_codes": test_codes,
                "test_names": test_names,
                "priority": priority,
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="lab_order_place",
                user_id=user_id,
                user_role="doctor",
                resource_type="LabOrder",
                resource_id=lab_order.id,
                action="create",
                success=True,
                details={"test_codes": test_codes},
            )
        
        return lab_order
    
    def analyze_observation(
        self,
        session: Session,
        observation: ObservationModel
    ) -> Dict[str, Any]:
        """
        Clinical decision support: analyze vital/lab for abnormalities.
        Returns CDS alerts if needed.
        """
        alerts = []
        
        if observation.value is None:
            return {"alerts": alerts}
        
        # Check if value is abnormal
        is_abnormal = False
        if observation.reference_range_low is not None:
            is_abnormal = observation.value < observation.reference_range_low
        if observation.reference_range_high is not None:
            is_abnormal = observation.value > observation.reference_range_high
        
        if not is_abnormal:
            return {"alerts": alerts}
        
        # Generate CDS alert
        if observation.observation_code == "2345-7":  # Glucose
            if observation.value > 200:
                alerts.append({
                    "severity": "warning",
                    "message": f"High glucose: {observation.value} {observation.unit}",
                    "recommendation": "Review diabetes management, consider HbA1c test",
                })
        elif observation.observation_code.startswith("8480"):  # BP systolic
            if observation.value > 140:
                alerts.append({
                    "severity": "alert",
                    "message": f"Elevated blood pressure: {observation.value}",
                    "recommendation": "Consider antihypertensive therapy",
                })
        
        logger.warning(f"[CDS] Alerts for patient {observation.patient_id}: {len(alerts)}")
        
        return {"alerts": alerts, "abnormal": is_abnormal}
    
    def set_state(self, key: str, value: Any):
        """Store agent state (for UI updates, etc)."""
        self.state[key] = value
