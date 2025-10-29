"""
BRAINSAIT: Concrete agent implementations for DoctorLinc and PharmaLinc.
Shows domain-specific workflows, CDS, and inter-agent communication.
"""
import logging
from typing import Dict, Any, List
from datetime import datetime, timedelta

from brainsait_clinic.agents.base_agent import (
    BaseAgent, DomainEvent, EventType
)
from brainsait_clinic.security import (
    AuditLogger, RoleBasedAccessControl, AuditEventType
)

logger = logging.getLogger(__name__)


# ==================== DOCTORLINC ====================

class DoctorLinc(BaseAgent):
    """
    BRAINSAIT: Clinical decision support agent for physicians.
    
    Capabilities:
    - View patient records & history
    - Clinical decision support (CDS) from lab/vitals
    - Create prescriptions → triggers pharmacy workflows
    - Order labs/imaging
    """
    
    def initialize(self):
        """Register to clinical events."""
        self.event_bus.subscribe(EventType.OBSERVATION_RECORDED, self._on_observation)
        self.event_bus.subscribe(EventType.LAB_RESULT_RECEIVED, self._on_lab_result)
        logger.info(f"[{self.agent_id}] Initialized CDS listeners")
    
    async def handle_event(self, event: DomainEvent):
        """BRAINSAIT: React to domain events (observations, lab results, etc.)."""
        logger.info(f"[{self.agent_id}] Handling {event.event_type.value}")
        
        if event.event_type == EventType.OBSERVATION_RECORDED:
            await self._on_observation(event)
        elif event.event_type == EventType.LAB_RESULT_RECEIVED:
            await self._on_lab_result(event)
    
    async def _on_observation(self, event: DomainEvent):
        """
        BRAINSAIT: Clinical decision support triggered by vital signs.
        Example: Alert if glucose > 200 mg/dL or BP > 140/90.
        """
        payload = event.payload
        obs_type = payload.get("observation_type")  # e.g., "glucose", "blood_pressure"
        value = payload.get("value")
        unit = payload.get("unit")
        
        logger.info(f"[CDS] Analyzing {obs_type}={value}{unit}")
        
        # BRAINSAIT: Simple CDS rules (extend with FHIR CDS Hooks)
        alerts = []
        
        if obs_type == "glucose" and isinstance(value, (int, float)):
            if value > 200:
                alerts.append({
                    "severity": "warning",
                    "message": "High glucose detected (>200 mg/dL). Consider intervention.",
                    "recommendation": "Review diabetes management, check HbA1c",
                })
        elif obs_type == "blood_pressure" and isinstance(value, dict):
            systolic = value.get("systolic", 0)
            diastolic = value.get("diastolic", 0)
            if systolic > 140 or diastolic > 90:
                alerts.append({
                    "severity": "alert",
                    "message": f"Elevated BP: {systolic}/{diastolic}",
                    "recommendation": "Consider antihypertensive therapy",
                })
        
        if alerts:
            logger.warning(f"[CDS] Alerts for patient {event.aggregate_id}: {alerts}")
            # BRAINSAIT: Emit CDS alert to UI + audit
            self.set_state("cds_alerts", alerts)
    
    async def _on_lab_result(self, event: DomainEvent):
        """BRAINSAIT: Analyze lab results for abnormalities."""
        payload = event.payload
        test_name = payload.get("test_name")
        result = payload.get("result")
        reference_range = payload.get("reference_range")
        
        logger.info(f"[CDS] Lab result: {test_name}={result}")
        
        abnormal = False
        if reference_range:
            low, high = reference_range.get("low"), reference_range.get("high")
            if isinstance(result, (int, float)):
                abnormal = result < low or result > high
        
        if abnormal:
            logger.warning(f"[CDS] Abnormal lab: {test_name}={result}")
    
    def create_prescription(
        self,
        patient_id: str,
        medication_code: str,
        dosage: str,
        frequency: str,
        duration_days: int,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        BRAINSAIT: Create prescription → emit event for pharmacy.
        
        HIPAA: Audit all prescriptions. Role-check: only doctors can prescribe.
        """
        # BRAINSAIT: RBAC check
        RoleBasedAccessControl.require_permission("doctor", "doctorlinc", "prescribe")
        
        # Create prescription record
        prescription = {
            "prescription_id": f"rx-{patient_id}-{int(datetime.utcnow().timestamp())}",
            "patient_id": patient_id,
            "medication_code": medication_code,
            "dosage": dosage,
            "frequency": frequency,
            "duration_days": duration_days,
            "created_at": datetime.utcnow().isoformat(),
            "status": "pending",
        }
        
        # BRAINSAIT: Emit domain event
        event = self.emit_event(
            event_type=EventType.PRESCRIPTION_CREATED,
            aggregate_id=prescription["prescription_id"],
            aggregate_type="MedicationRequest",
            payload=prescription,
            user_id=user_id,
        )
        
        logger.info(f"[DoctorLinc] Prescription created: {prescription['prescription_id']}")
        
        return prescription
    
    def order_lab_test(
        self,
        patient_id: str,
        test_codes: List[str],
        notes: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """BRAINSAIT: Order lab tests → emit to LabLinc."""
        lab_order = {
            "order_id": f"lab-{patient_id}-{int(datetime.utcnow().timestamp())}",
            "patient_id": patient_id,
            "test_codes": test_codes,
            "notes": notes,
            "created_at": datetime.utcnow().isoformat(),
            "status": "pending",
        }
        
        event = self.emit_event(
            event_type=EventType.LAB_ORDER_PLACED,
            aggregate_id=lab_order["order_id"],
            aggregate_type="ServiceRequest",
            payload=lab_order,
            user_id=user_id,
        )
        
        logger.info(f"[DoctorLinc] Lab order placed: {lab_order['order_id']}")
        
        return lab_order


# ==================== PHARMALINC ====================

class PharmaLinc(BaseAgent):
    """
    BRAINSAIT: Pharmacy management agent.
    
    Capabilities:
    - Listen for prescriptions from DoctorLinc
    - Verify drug interactions & contraindications
    - Manage pharmacy inventory
    - Dispense medications
    - Track patient compliance
    """
    
    def initialize(self):
        """Register to prescription events."""
        self.event_bus.subscribe(
            EventType.PRESCRIPTION_CREATED,
            self._on_prescription_created
        )
        self.event_bus.subscribe(
            EventType.PRESCRIPTION_APPROVED,
            self._on_prescription_approved
        )
        logger.info(f"[{self.agent_id}] Initialized pharmacy listeners")
    
    async def handle_event(self, event: DomainEvent):
        """React to prescription events."""
        if event.event_type == EventType.PRESCRIPTION_CREATED:
            await self._on_prescription_created(event)
        elif event.event_type == EventType.PRESCRIPTION_APPROVED:
            await self._on_prescription_approved(event)
    
    async def _on_prescription_created(self, event: DomainEvent):
        """
        BRAINSAIT: Auto-verify prescription for drug interactions.
        """
        payload = event.payload
        medication_code = payload.get("medication_code")
        patient_id = event.aggregate_id
        
        logger.info(f"[PharmaLinc] Verifying prescription for patient {patient_id}")
        
        # BRAINSAIT: Check drug interactions (simplified)
        interactions = await self._check_drug_interactions(
            patient_id, medication_code
        )
        
        if interactions:
            logger.warning(
                f"[PharmaLinc] Drug interaction alert: {interactions}"
            )
            self.set_state("interaction_alerts", interactions)
            # BRAINSAIT: Could auto-reject or flag for pharmacist review
        else:
            logger.info(f"[PharmaLinc] No interactions detected")
    
    async def _on_prescription_approved(self, event: DomainEvent):
        """BRAINSAIT: Dispense medication."""
        payload = event.payload
        dosage = payload.get("dosage")
        frequency = payload.get("frequency")
        
        logger.info(f"[PharmaLinc] Dispensing: {dosage} {frequency}")
        
        # BRAINSAIT: Update inventory, generate label, log dispensation
    
    async def _check_drug_interactions(
        self,
        patient_id: str,
        medication_code: str
    ) -> List[Dict[str, Any]]:
        """
        BRAINSAIT: Check for drug-drug, drug-allergy interactions.
        Stub: Replace with external drug interaction database (FDA, DrugBank).
        """
        # Simplified example: check against known interactions
        KNOWN_INTERACTIONS = {
            "warfarin": ["aspirin", "nsaid"],
            "metformin": ["contrast_agent"],
            "lisinopril": ["potassium_supplements"],
        }
        
        interactions = []
        
        # TODO: Fetch patient's current medications & allergies from DB
        patient_meds = []  # [med_code, med_code, ...]
        patient_allergies = []
        
        # Check new med against current meds
        if medication_code in KNOWN_INTERACTIONS:
            for existing_med in patient_meds:
                if existing_med in KNOWN_INTERACTIONS[medication_code]:
                    interactions.append({
                        "drug1": medication_code,
                        "drug2": existing_med,
                        "severity": "warning",
                    })
        
        # Check new med against allergies
        if medication_code in patient_allergies:
            interactions.append({
                "drug": medication_code,
                "allergy": medication_code,
                "severity": "critical",
            })
        
        return interactions
    
    def dispense_medication(
        self,
        prescription_id: str,
        lot_number: str,
        expiry_date: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """BRAINSAIT: Dispense & audit."""
        dispensation = {
            "dispensation_id": f"disp-{prescription_id}-{int(datetime.utcnow().timestamp())}",
            "prescription_id": prescription_id,
            "lot_number": lot_number,
            "expiry_date": expiry_date,
            "dispensed_at": datetime.utcnow().isoformat(),
        }
        
        # Audit: HIPAA requires logging of all medication dispensations
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type=AuditEventType.PRESCRIPTION_CREATE,
                user_id=user_id,
                user_role="pharmacist",
                resource_type="Medication",
                resource_id=prescription_id,
                action="dispensed",
                details=dispensation,
            )
        
        logger.info(f"[PharmaLinc] Medication dispensed: {dispensation['dispensation_id']}")
        
        return dispensation