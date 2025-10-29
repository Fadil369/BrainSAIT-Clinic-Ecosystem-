"""
BRAINSAIT PharmaLinc Agent - Enhanced with database integration.
Pharmacy management, drug interaction checking, dispensation tracking.
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from brainsait_clinic.db.models import (
    PatientModel,
    PrescriptionModel,
    PrescriptionStatus,
)

logger = logging.getLogger(__name__)


class PharmaLinc:
    """
    BRAINSAIT PharmaLinc Agent (enhanced).
    
    Capabilities:
    - Listen for prescriptions from DoctorLinc
    - Verify drug interactions & contraindications
    - Manage pharmacy inventory
    - Dispense medications → update DB, emit events
    - Track patient compliance
    """
    
    def __init__(self, agent_id: str, name: str, event_bus, audit_logger=None):
        self.agent_id = agent_id
        self.name = name
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        self.state = {}
        logger.info(f"[{self.agent_id}] Initialized")
    
    def get_pending_prescriptions(
        self,
        session: Session,
        patient_id: Optional[str] = None,
        limit: int = 50
    ) -> List[PrescriptionModel]:
        """Retrieve pending prescriptions from database."""
        query = session.query(PrescriptionModel).filter(
            PrescriptionModel.status == PrescriptionStatus.PENDING.value,
            PrescriptionModel.is_deleted == False,
        )
        
        if patient_id:
            query = query.filter(PrescriptionModel.patient_id == patient_id)
        
        prescriptions = query.order_by(
            PrescriptionModel.created_at.asc()
        ).limit(limit).all()
        
        return prescriptions
    
    def verify_prescription(
        self,
        session: Session,
        prescription_id: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Verify prescription: check interactions, allergies, inventory.
        Update prescription status → emit event.
        """
        prescription = session.query(PrescriptionModel).filter_by(
            id=prescription_id,
            is_deleted=False
        ).first()
        
        if not prescription:
            raise ValueError(f"Prescription {prescription_id} not found")
        
        # Get patient record
        patient = session.query(PatientModel).filter_by(
            id=prescription.patient_id,
            is_deleted=False
        ).first()
        
        if not patient:
            raise ValueError(f"Patient {prescription.patient_id} not found")
        
        # Check contraindications
        contraindications = self._check_interactions(
            session,
            prescription.patient_id,
            prescription.medication_code,
        )
        
        # Check inventory (simplified - would integrate with pharmacy system)
        in_stock = self._check_inventory(prescription.medication_code)
        
        if contraindications:
            logger.warning(
                f"[PharmaLinc] Contraindications detected in rx {prescription_id}: "
                f"{contraindications}"
            )
            prescription.contraindication_alerts = contraindications
            session.commit()
            
            # Emit alert event
            if self.event_bus:
                self.event_bus.emit("prescription.interaction_alert", {
                    "prescription_id": prescription_id,
                    "contraindications": contraindications,
                })
            
            return {
                "status": "alert",
                "contraindications": contraindications,
                "in_stock": in_stock,
            }
        
        if not in_stock:
            logger.warning(f"[PharmaLinc] Medication out of stock: {prescription.medication_code}")
            
            if self.event_bus:
                self.event_bus.emit("prescription.out_of_stock", {
                    "prescription_id": prescription_id,
                    "medication": prescription.medication_code,
                })
            
            return {
                "status": "out_of_stock",
                "contraindications": [],
                "in_stock": False,
            }
        
        # Mark as verified/approved
        prescription.status = PrescriptionStatus.APPROVED.value
        prescription.verified_by = user_id
        prescription.verified_at = datetime.utcnow()
        session.commit()
        
        logger.info(
            f"[PharmaLinc] Prescription verified & approved: {prescription_id} "
            f"by pharmacist {user_id}"
        )
        
        # Emit approval event
        if self.event_bus:
            self.event_bus.emit("prescription.approved", {
                "prescription_id": prescription_id,
                "patient_id": prescription.patient_id,
                "medication": prescription.medication_code,
                "verified_by": user_id,
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="prescription_verify",
                user_id=user_id,
                user_role="pharmacist",
                resource_type="Prescription",
                resource_id=prescription_id,
                action="update",
                success=True,
                details={"status": "approved"},
            )
        
        return {
            "status": "approved",
            "contraindications": [],
            "in_stock": True,
        }
    
    def dispense_medication(
        self,
        session: Session,
        prescription_id: str,
        lot_number: str,
        expiry_date: str,
        quantity: int,
        user_id: str,
    ) -> Dict[str, Any]:
        """Dispense medication → update DB → emit event."""
        prescription = session.query(PrescriptionModel).filter_by(
            id=prescription_id,
            is_deleted=False,
        ).first()
        
        if not prescription:
            raise ValueError(f"Prescription {prescription_id} not found")
        
        if prescription.status != PrescriptionStatus.APPROVED.value:
            raise ValueError(
                f"Cannot dispense prescription in status: {prescription.status}"
            )
        
        # Update prescription with dispensation info
        prescription.status = PrescriptionStatus.DISPENSED.value
        prescription.dispensed_by = user_id
        prescription.dispensed_at = datetime.utcnow()
        prescription.lot_number = lot_number
        prescription.expiry_date = datetime.fromisoformat(expiry_date)
        session.commit()
        
        logger.info(
            f"[PharmaLinc] Medication dispensed: {prescription_id} "
            f"by pharmacy tech {user_id}"
        )
        
        # Emit dispensation event
        if self.event_bus:
            self.event_bus.emit("prescription.dispensed", {
                "prescription_id": prescription_id,
                "patient_id": prescription.patient_id,
                "medication": prescription.medication_code,
                "quantity": quantity,
                "lot_number": lot_number,
                "dispensed_at": prescription.dispensed_at.isoformat(),
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="prescription_dispense",
                user_id=user_id,
                user_role="pharmacy_tech",
                resource_type="Prescription",
                resource_id=prescription_id,
                action="update",
                success=True,
                details={
                    "lot_number": lot_number,
                    "expiry_date": expiry_date,
                    "quantity": quantity,
                },
            )
        
        return {
            "prescription_id": prescription_id,
            "status": "dispensed",
            "dispensed_at": prescription.dispensed_at.isoformat(),
            "lot_number": lot_number,
        }
    
    def _check_interactions(
        self,
        session: Session,
        patient_id: str,
        medication_code: str,
    ) -> List[Dict[str, Any]]:
        """Check for drug-drug interactions and allergies."""
        interactions = []
        
        # Fetch patient record
        patient = session.query(PatientModel).filter_by(
            id=patient_id,
            is_deleted=False,
        ).first()
        
        if not patient:
            return interactions
        
        # Check allergies
        if patient.allergies and medication_code in patient.allergies:
            interactions.append({
                "type": "allergy",
                "drug": medication_code,
                "severity": "critical",
            })
        
        # Fetch current active prescriptions
        current_prescriptions = session.query(PrescriptionModel).filter(
            PrescriptionModel.patient_id == patient_id,
            PrescriptionModel.status.in_([
                PrescriptionStatus.APPROVED.value,
                PrescriptionStatus.DISPENSED.value,
            ]),
            PrescriptionModel.is_deleted == False,
        ).all()
        
        # Check drug-drug interactions (extend with external DB)
        KNOWN_INTERACTIONS = {
            "warfarin": ["aspirin", "nsaid"],
            "metformin": ["contrast"],
            "lisinopril": ["potassium"],
        }
        
        med_base = medication_code.split(":")[0].lower()  # Extract base code
        
        for existing_rx in current_prescriptions:
            existing_base = existing_rx.medication_code.split(":")[0].lower()
            
            if med_base in KNOWN_INTERACTIONS:
                if existing_base in KNOWN_INTERACTIONS[med_base]:
                    interactions.append({
                        "type": "drug_interaction",
                        "drug1": medication_code,
                        "drug2": existing_rx.medication_code,
                        "severity": "warning",
                    })
        
        return interactions
    
    def _check_inventory(self, medication_code: str) -> bool:
        """Check if medication is in stock (stub - integrate with pharmacy system)."""
        # TODO: Connect to actual pharmacy inventory system
        return True
    
    def set_state(self, key: str, value: Any):
        """Store agent state."""
        self.state[key] = value
