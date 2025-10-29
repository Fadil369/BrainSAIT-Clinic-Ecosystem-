"""
BRAINSAIT FHIR Patient Resource Model.
Pydantic schema for validating patient data per FHIR R4 standard.
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class ContactPoint(BaseModel):
    """FHIR ContactPoint - phone, email, etc."""
    system: str = Field(..., description="phone | fax | email | pager | url | sms | other")
    value: str = Field(..., description="The actual contact point details")
    use: Optional[str] = None  # "home | work | temp | old | mobile"
    period: Optional[dict] = None  # {start, end}


class Address(BaseModel):
    """FHIR Address - street, city, postal code, etc."""
    use: Optional[str] = None  # "home | work | temp | old | billing"
    type: Optional[str] = None  # "postal | physical | both"
    text: Optional[str] = None
    line: Optional[List[str]] = None
    city: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None


class Patient(BaseModel):
    """
    BRAINSAIT FHIR Patient Resource (simplified).
    https://www.hl7.org/fhir/patient.html
    """
    resource_type: str = Field(default="Patient", description="Patient")
    id: str = Field(..., description="Logical id of this resource")
    identifier: Optional[List[dict]] = None  # {system, value} for insurance, national ID
    
    # Active status
    active: bool = Field(default=True)
    
    # Name & Demographics
    name: List[dict] = Field(..., description="A name associated with the patient")
    gender: Optional[str] = Field(None, description="male | female | other | unknown")
    birth_date: Optional[str] = Field(None, description="The date of birth for the patient (YYYY-MM-DD)")
    
    # Contact details
    telecom: Optional[List[ContactPoint]] = None
    address: Optional[List[Address]] = None
    
    # Emergency contact
    contact: Optional[List[dict]] = None
    
    # Languages, relationships
    communication: Optional[List[dict]] = None
    
    # Metadata
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    class Config:
        schema_extra = {
            "example": {
                "resourceType": "Patient",
                "id": "patient-123",
                "identifier": [{"system": "nphies", "value": "2210012345"}],
                "active": True,
                "name": [{"given": ["Ahmed"], "family": "Al-Khalifa"}],
                "gender": "male",
                "birthDate": "1985-03-15",
                "telecom": [
                    {"system": "phone", "value": "+966501234567"},
                    {"system": "email", "value": "ahmed@example.com"}
                ],
                "address": [
                    {
                        "use": "home",
                        "type": "physical",
                        "line": ["123 Riyadh St"],
                        "city": "Riyadh",
                        "state": "Riyadh",
                        "country": "SA"
                    }
                ]
            }
        }
