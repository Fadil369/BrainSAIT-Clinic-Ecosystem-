"""
BRAINSAIT RadioLinc Agent - Radiology order and image management.
"""
import logging
from typing import Optional
from datetime import datetime
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class RadioLinc:
    """
    BRAINSAIT RadioLinc Agent.
    
    Capabilities:
    - Process imaging orders (X-ray, CT, MRI, ultrasound)
    - Upload DICOM images
    - Generate reports
    - Emit imaging completion events
    """
    
    def __init__(self, agent_id: str, name: str, event_bus, audit_logger=None):
        self.agent_id = agent_id
        self.name = name
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        logger.info(f"[{self.agent_id}] Initialized")
    
    def upload_dicom(
        self,
        order_id: str,
        patient_id: str,
        modality: str,  # "CT", "MRI", "XR", "US"
        study_description: str,
        file_path: str,
        user_id: str = None,
    ) -> dict:
        """
        Upload DICOM image → store reference → emit event.
        """
        logger.info(
            f"[RadioLinc] DICOM upload: {modality} study for patient {patient_id}"
        )
        
        # TODO: Integrate with PACS (Picture Archiving and Communication System)
        # For now, store reference
        
        dicom_metadata = {
            "dicom_id": f"dicom-{order_id}-{int(datetime.utcnow().timestamp())}",
            "order_id": order_id,
            "patient_id": patient_id,
            "modality": modality,
            "study_description": study_description,
            "file_path": file_path,
            "uploaded_at": datetime.utcnow().isoformat(),
            "uploaded_by": user_id,
        }
        
        # Emit event
        if self.event_bus:
            self.event_bus.emit("imaging.uploaded", {
                "dicom_id": dicom_metadata["dicom_id"],
                "order_id": order_id,
                "patient_id": patient_id,
                "modality": modality,
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="imaging_upload",
                user_id=user_id,
                user_role="radiologist",
                resource_type="DicomStudy",
                resource_id=dicom_metadata["dicom_id"],
                action="create",
                success=True,
                details={"modality": modality},
            )
        
        return dicom_metadata
    
    def generate_report(
        self,
        dicom_id: str,
        findings: str,
        impression: str,
        user_id: str = None,
    ) -> dict:
        """Generate radiology report → emit event."""
        logger.info(f"[RadioLinc] Generating report for DICOM {dicom_id}")
        
        report = {
            "report_id": f"report-{dicom_id}",
            "dicom_id": dicom_id,
            "findings": findings,
            "impression": impression,
            "generated_at": datetime.utcnow().isoformat(),
            "generated_by": user_id,
        }
        
        # Emit event
        if self.event_bus:
            self.event_bus.emit("imaging.report_generated", {
                "report_id": report["report_id"],
                "dicom_id": dicom_id,
            })
        
        # Audit
        if self.audit_logger:
            self.audit_logger.log_event(
                event_type="imaging_report",
                user_id=user_id,
                user_role="radiologist",
                resource_type="RadiologyReport",
                resource_id=report["report_id"],
                action="create",
                success=True,
            )
        
        return report
