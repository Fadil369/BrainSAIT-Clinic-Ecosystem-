"""
BRAINSAIT FHIR MedicationRequest Resource (Prescription).
Pydantic schema for prescription data per FHIR R4 standard.
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class MedicationRequest(BaseModel):
    """
    BRAINSAIT FHIR MedicationRequest Resource.
    Represents a prescription created by a doctor.
    https://www.hl7.org/fhir/medicationrequest.html
    """
    resource_type: str = Field(default="MedicationRequest")
    id: str = Field(..., description="Logical id of this prescription")
    
    # Status
    status: str = Field(default="active", description="active | on-hold | cancelled | completed | entered-in-error | stopped | unknown")
    intent: str = Field(default="order", description="proposal | plan | order | original-order | reflex-order | filler-order | instance-order | option")
    
    # Patient & Prescriber
    patient_id: str = Field(..., description="Who or what medication is for")
    prescriber_id: str = Field(..., description="Who ordered this prescription (doctor ID)")
    
    # Medication
    medication_code: str = Field(..., description="SNOMED-CT code for medication")
    medication_name: Optional[str] = None
    
    # Dosage Instructions
    dosage: Optional[str] = None  # e.g., "100mg"
    frequency: Optional[str] = None  # e.g., "twice daily"
    route: Optional[str] = Field(None, description="oral | IV | IM | topical | etc")
    duration_days: Optional[int] = None
    
    # Timing details
    effective_start: Optional[datetime] = None
    effective_end: Optional[datetime] = None
    
    # Pharmacy-specific
    quantity: Optional[int] = None  # Number of tablets/units
    refills: Optional[int] = None
    notes: Optional[str] = None
    
    # Contraindication checks
    contraindications: Optional[list] = Field(default=[], description="Drug interactions, allergies, etc")
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None
    dispensed_by: Optional[str] = None
    dispensed_at: Optional[datetime] = None
    
    class Config:
        schema_extra = {
            "example": {
                "resourceType": "MedicationRequest",
                "id": "rx-patient-123-1704110400",
                "status": "active",
                "intent": "order",
                "patientId": "patient-123",
                "prescriberId": "doctor-456",
                "medicationCode": "SNOMED:76643001",
                "medicationName": "Aspirin",
                "dosage": "100mg",
                "frequency": "once daily",
                "route": "oral",
                "durationDays": 30,
                "quantity": 30,
                "notes": "Take with food",
                "contraindications": [],
                "createdAt": "2024-01-01T10:00:00Z",
                "verifiedBy": "pharmacist-789",
                "verifiedAt": "2024-01-01T10:15:00Z"
            }
        }
