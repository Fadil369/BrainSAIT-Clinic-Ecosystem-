"""
BRAINSAIT LabLinc Agent - Lab order processing and result handling.
"""
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from sqlalchemy.orm import Session

from brainsait_clinic.db.models import LabOrderModel, ObservationModel, ObservationStatus

logger = logging.getLogger(__name__)


class LabLinc:
    """
    BRAINSAIT LabLinc Agent.
    
    Capabilities:
    - Process lab orders
    - Track sample collection (barcode)
    - Submit lab results → create observations
    - Emit result events for doctor CDS
    """
    
    def __init__(self, agent_id: str, name: str, event_bus, audit_logger=None):
        self.agent_id = agent_id
        self.name = name
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        logger.info(f"[{self.agent_id}] Initialized")
    
    def process_lab_order(
        self,
        session: Session,
        order_id: str,
        barcode: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """Process lab order (generate barcode, mark as in-progress)."""
        lab_order = session.query(LabOrderModel).filter_by(
            id=order_id,
            is_deleted=False,
        ).first()
        
        if not lab_order:
            raise ValueError(f"Lab order {order_id} not found")
        
        # Update order status
        lab_order.status = "in_progress"
        lab_order.barcode = barcode
        lab_order.processed_by = user_id
        lab_order.processed_at = datetime.utcnow()
        session.commit()
        
        logger.info(f"[LabLinc] Lab order in progress: {order_id} barcode={barcode}")
        
        # Emit event
        if self.event_bus:
            self.event_bus.emit("lab_order.processed", {
                "order_id": order_id,
                "barcode": barcode,
                "status": "in_progress",
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="lab_order_process",
                user_id=user_id,
                user_role="lab_tech",
                resource_type="LabOrder",
                resource_id=order_id,
                action="update",
                success=True,
                details={"barcode": barcode},
            )
        
        return {"order_id": order_id, "status": "in_progress"}
    
    def submit_lab_result(
        self,
        session: Session,
        order_id: str,
        test_code: str,
        test_name: str,
        result_value: float,
        result_unit: str,
        reference_range_low: Optional[float] = None,
        reference_range_high: Optional[float] = None,
        user_id: str = None,
    ) -> ObservationModel:
        """
        Submit lab result → create observation → emit for doctor.
        """
        lab_order = session.query(LabOrderModel).filter_by(
            id=order_id,
            is_deleted=False,
        ).first()
        
        if not lab_order:
            raise ValueError(f"Lab order {order_id} not found")
        
        # Determine interpretation
        interpretation = "normal"
        if reference_range_high and result_value > reference_range_high:
            interpretation = "high"
        elif reference_range_low and result_value < reference_range_low:
            interpretation = "low"
        
        # Create observation for lab result
        observation = ObservationModel(
            fhir_id=f"obs-lab-{order_id}-{test_code}",
            patient_id=lab_order.patient_id,
            observation_code=test_code,
            observation_type="lab",
            observation_name=test_name,
            value=result_value,
            unit=result_unit,
            reference_range_low=reference_range_low,
            reference_range_high=reference_range_high,
            status=ObservationStatus.FINAL.value,
            interpretation=interpretation,
            recorded_by=user_id,
            observation_timestamp=datetime.utcnow(),
            created_by=user_id,
        )
        
        session.add(observation)
        
        # Update lab order with result
        if not lab_order.results:
            lab_order.results = {}
        
        lab_order.results[test_name] = {
            "value": result_value,
            "unit": result_unit,
            "interpretation": interpretation,
        }
        
        lab_order.status = "completed"
        session.commit()
        session.refresh(observation)
        
        logger.info(
            f"[LabLinc] Lab result submitted: {test_name}={result_value} {result_unit} "
            f"({interpretation})"
        )
        
        # Emit result event (triggers doctor CDS)
        if self.event_bus:
            self.event_bus.emit("lab_result.received", {
                "observation_id": observation.id,
                "order_id": order_id,
                "patient_id": lab_order.patient_id,
                "test_code": test_code,
                "test_name": test_name,
                "result": result_value,
                "unit": result_unit,
                "interpretation": interpretation,
                "reference_range": {
                    "low": reference_range_low,
                    "high": reference_range_high,
                },
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="lab_result_submit",
                user_id=user_id,
                user_role="lab_tech",
                resource_type="Observation",
                resource_id=observation.id,
                action="create",
                success=True,
                details={
                    "test_name": test_name,
                    "result": result_value,
                    "interpretation": interpretation,
                },
            )
        
        return observation
