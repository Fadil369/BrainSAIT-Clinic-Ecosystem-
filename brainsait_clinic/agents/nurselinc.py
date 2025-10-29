"""
BRAINSAIT NurseLinc Agent - Nursing workflows, vitals recording.
"""
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from brainsait_clinic.db.models import ObservationModel, ObservationStatus

logger = logging.getLogger(__name__)


class NurseLinc:
    """
    BRAINSAIT NurseLinc Agent.
    
    Capabilities:
    - Record vital signs (BP, temperature, glucose, O2)
    - Triage patients
    - Pre-appointment checks
    - Emit observation events for CDS
    """
    
    def __init__(self, agent_id: str, name: str, event_bus, audit_logger=None):
        self.agent_id = agent_id
        self.name = name
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        logger.info(f"[{self.agent_id}] Initialized")
    
    def record_vitals(
        self,
        session: Session,
        patient_id: str,
        vital_type: str,  # "blood_pressure", "temperature", "pulse", "glucose"
        value: float,
        unit: str,
        reference_range_low: Optional[float] = None,
        reference_range_high: Optional[float] = None,
        user_id: str = None,
    ) -> ObservationModel:
        """Record vital signs → store in DB → emit event for CDS."""
        # Map vital type to LOINC code
        LOINC_CODES = {
            "blood_pressure_systolic": "8480-6",
            "blood_pressure_diastolic": "8462-4",
            "temperature": "8310-5",
            "pulse": "8867-4",
            "glucose": "2345-7",
            "oxygen_saturation": "59408-5",
        }
        
        loinc_code = LOINC_CODES.get(vital_type, "0-0")
        
        # Determine if abnormal
        interpretation = "normal"
        if reference_range_high and value > reference_range_high:
            interpretation = "high"
        elif reference_range_low and value < reference_range_low:
            interpretation = "low"
        
        if interpretation != "normal" and (
            (reference_range_high and value > reference_range_high * 1.5) or
            (reference_range_low and value < reference_range_low * 0.5)
        ):
            interpretation = "critical"
        
        # Create observation
        observation = ObservationModel(
            fhir_id=f"obs-{patient_id}-{vital_type}-{int(datetime.utcnow().timestamp())}",
            patient_id=patient_id,
            observation_code=loinc_code,
            observation_type="vital",
            observation_name=vital_type.replace("_", " ").title(),
            value=value,
            unit=unit,
            reference_range_low=reference_range_low,
            reference_range_high=reference_range_high,
            status=ObservationStatus.FINAL.value,
            interpretation=interpretation,
            recorded_by=user_id,
            observation_timestamp=datetime.utcnow(),
            created_by=user_id,
        )
        
        session.add(observation)
        session.commit()
        session.refresh(observation)
        
        logger.info(
            f"[NurseLinc] Vital recorded: {vital_type}={value} {unit} "
            f"({interpretation}) for patient {patient_id}"
        )
        
        # Emit observation event (triggers CDS)
        if self.event_bus:
            self.event_bus.emit("observation.recorded", {
                "observation_id": observation.id,
                "patient_id": patient_id,
                "observation_type": vital_type,
                "value": value,
                "unit": unit,
                "interpretation": interpretation,
                "recorded_by": user_id,
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="vital_record",
                user_id=user_id,
                user_role="nurse",
                resource_type="Observation",
                resource_id=observation.id,
                action="create",
                success=True,
                details={
                    "vital_type": vital_type,
                    "value": value,
                    "interpretation": interpretation,
                },
            )
        
        return observation
