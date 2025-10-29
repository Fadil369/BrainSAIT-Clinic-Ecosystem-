"""
BRAINSAIT FHIR Observation Resource Model.
Pydantic schema for vitals and lab results per FHIR R4 standard.
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime


class ReferenceRange(BaseModel):
    """Reference range for an observation value."""
    low: Optional[float] = None
    high: Optional[float] = None
    text: Optional[str] = None


class Observation(BaseModel):
    """
    BRAINSAIT FHIR Observation Resource.
    Represents vitals (BP, temperature) or lab results (glucose, CBC, etc).
    https://www.hl7.org/fhir/observation.html
    """
    resource_type: str = Field(default="Observation")
    id: str = Field(..., description="Logical id of this observation")
    
    # Status
    status: str = Field(default="final", description="registered | preliminary | final | amended | corrected | cancelled | entered-in-error | unknown")
    category: Optional[str] = Field(None, description="vital-signs | laboratory | imaging | etc")
    
    # What was observed
    code: str = Field(..., description="LOINC code for the observation (e.g., '2345-7' for glucose)")
    code_display: Optional[str] = None
    observation_type: Optional[str] = None  # "vital", "lab", "imaging"
    observation_name: Optional[str] = None  # Human-readable name
    
    # Who and when
    patient_id: str = Field(..., description="Patient ID")
    performer_id: Optional[str] = None  # Nurse, lab tech, radiologist
    recorded_by: Optional[str] = None
    observation_timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    # The result
    value: Optional[float] = None
    value_string: Optional[str] = None  # For non-numeric results
    unit: Optional[str] = None  # e.g., "mg/dL", "mmol/L", "bpm"
    
    # Reference range & interpretation
    reference_range: Optional[ReferenceRange] = None
    interpretation: Optional[str] = Field(None, description="normal | high | low | critical | etc")
    
    # Additional context
    body_site: Optional[str] = None  # For physical exams
    method: Optional[str] = None  # How was it measured
    device: Optional[str] = None  # Thermometer, glucometer, etc
    specimen: Optional[str] = None  # Blood type for lab tests
    
    # Notes
    notes: Optional[str] = None
    components: Optional[Dict[str, Any]] = None  # For composite observations (e.g., BP = systolic + diastolic)
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        schema_extra = {
            "example": {
                "resourceType": "Observation",
                "id": "obs-patient-123-glucose",
                "status": "final",
                "category": "laboratory",
                "code": "2345-7",
                "codeDisplay": "Glucose [Mass/volume] in Blood",
                "observationType": "lab",
                "observationName": "Blood Glucose",
                "patientId": "patient-123",
                "performerId": "lab-tech-789",
                "recordedBy": "nurse-456",
                "observationTimestamp": "2024-01-01T09:30:00Z",
                "value": 220,
                "unit": "mg/dL",
                "referenceRange": {
                    "low": 70,
                    "high": 100,
                    "text": "Normal fasting glucose"
                },
                "interpretation": "high",
                "notes": "Patient fasting for 12 hours",
                "createdAt": "2024-01-01T09:35:00Z"
            }
        }
