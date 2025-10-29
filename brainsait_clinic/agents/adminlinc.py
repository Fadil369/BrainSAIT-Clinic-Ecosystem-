"""
BRAINSAIT AdminLinc Agent - Administrative workflows (scheduling, billing, etc).
"""
import logging
from typing import Optional
from datetime import datetime
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class AdminLinc:
    """
    BRAINSAIT AdminLinc Agent.
    
    Capabilities:
    - Schedule appointments
    - Manage billing/invoicing
    - Handle patient registration
    - Emit scheduling events
    """
    
    def __init__(self, agent_id: str, name: str, event_bus, audit_logger=None):
        self.agent_id = agent_id
        self.name = name
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        logger.info(f"[{self.agent_id}] Initialized")
    
    def schedule_appointment(
        self,
        patient_id: str,
        practitioner_id: str,
        appointment_datetime: str,  # ISO format
        appointment_type: str,  # "consultation", "checkup", "follow-up"
        notes: Optional[str] = None,
        user_id: str = None,
    ) -> dict:
        """
        Schedule appointment → store in DB → emit event.
        """
        logger.info(
            f"[AdminLinc] Scheduling {appointment_type} for patient {patient_id} "
            f"with {practitioner_id}"
        )
        
        # TODO: Create appointment in DB
        appointment = {
            "appointment_id": f"appt-{patient_id}-{int(datetime.utcnow().timestamp())}",
            "patient_id": patient_id,
            "practitioner_id": practitioner_id,
            "appointment_datetime": appointment_datetime,
            "appointment_type": appointment_type,
            "notes": notes,
            "status": "scheduled",
            "created_at": datetime.utcnow().isoformat(),
            "created_by": user_id,
        }
        
        # Emit event
        if self.event_bus:
            self.event_bus.emit("appointment.scheduled", {
                "appointment_id": appointment["appointment_id"],
                "patient_id": patient_id,
                "practitioner_id": practitioner_id,
                "appointment_datetime": appointment_datetime,
                "appointment_type": appointment_type,
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="appointment_schedule",
                user_id=user_id,
                user_role="admin",
                resource_type="Appointment",
                resource_id=appointment["appointment_id"],
                action="create",
                success=True,
                details={"appointment_type": appointment_type},
            )
        
        return appointment
    
    def cancel_appointment(
        self,
        appointment_id: str,
        reason: Optional[str] = None,
        user_id: str = None,
    ) -> dict:
        """Cancel appointment → emit event."""
        logger.info(f"[AdminLinc] Cancelling appointment {appointment_id}")
        
        # TODO: Update appointment status in DB
        
        # Emit event
        if self.event_bus:
            self.event_bus.emit("appointment.cancelled", {
                "appointment_id": appointment_id,
                "reason": reason,
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="appointment_cancel",
                user_id=user_id,
                user_role="admin",
                resource_type="Appointment",
                resource_id=appointment_id,
                action="update",
                success=True,
                details={"reason": reason},
            )
        
        return {"appointment_id": appointment_id, "status": "cancelled"}
