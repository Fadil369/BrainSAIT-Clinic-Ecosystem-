# 📋 BrainSAIT Clinic Ecosystem - File Implementation Checklist

## 🔧 Core Files (Already Provided)

### ✅ Root Configuration
- **`config.py`** - Environment loading, role definitions, compliance levels
- **`security.py`** - AES-256 encryption, HIPAA audit logging, RBAC, webhook signing
- **`docker-compose.yml`** - Full stack: API, UI, DB, Redis, n8n, Monitoring
- **`Dockerfile`** - Multi-stage build (builder, production API, UI)
- **`requirements.txt`** - All Python dependencies
- **`.env.example`** - Environment template

### ✅ Event System
- **`agents/base_agent.py`** - Abstract `BaseAgent` class, `DomainEvent`, `EventType`
- **`events/bus.py`** - `EventBus` with local/Redis/webhook dispatch
- **`agents/registry.py`** - `AgentRegistry` for agent lifecycle management

### ✅ Concrete Agents
- **`agents/doctorlinc.py`** - Clinical decision support, prescription creation
- **`agents/pharmalinc.py`** - Drug interaction checking, dispensing

### ✅ Webhooks & Integration
- **`webhooks/dispatcher.py`** - n8n, Coolify, custom webhook dispatch + retry logic
- **`webhooks/receiver.py`** - Receive webhooks from external systems

### ✅ FastAPI
- **`api/app.py`** - FastAPI app with HIPAA middleware, agent endpoints, webhook receivers

### ✅ Implementation Guide
- **`IMPLEMENTATION_GUIDE.md`** - Architecture, integration examples, deployment

---

## 📝 Files to Create (Templates Provided Below)

### 1️⃣ Database Layer

#### `brainsait_clinic/db/base.py`
```python
"""BRAINSAIT: SQLAlchemy base + audit mixin."""
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import Column, String, DateTime, Boolean
from datetime import datetime

Base = declarative_base()

class AuditMixin:
    """BRAINSAIT: Auto-audit timestamps + user tracking."""
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_by = Column(String, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted = Column(Boolean, default=False)
```

#### `brainsait_clinic/db/patients.py`
```python
"""BRAINSAIT: Patient CRUD + audit."""
from sqlalchemy import Column, String, Integer
from brainsait_clinic.db.base import Base, AuditMixin

class PatientModel(Base, AuditMixin):
    __tablename__ = "patients"
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    gender = Column(String)
    age = Column(Integer)
    contact = Column(String)
    address = Column(String)

async def create_patient(session, data, user_id):
    """Create patient + audit."""
    patient = PatientModel(**data, created_by=user_id)
    session.add(patient)
    session.commit()
    return patient
```

#### `brainsait_clinic/db/audit_log.py`
```python
"""BRAINSAIT: HIPAA audit trail (7-year retention)."""
from sqlalchemy import Column, String, DateTime, JSON, Boolean, create_engine, event
from brainsait_clinic.db.base import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String, primary_key=True)
    timestamp = Column(DateTime, index=True)
    event_type = Column(String, index=True)
    user_id = Column(String, index=True)
    user_role = Column(String)
    resource_type = Column(String)
    resource_id = Column(String, index=True)
    action = Column(String)
    ip_address = Column(String)
    success = Column(Boolean)
    details = Column(JSON)
```

### 2️⃣ FHIR Models

#### `brainsait_clinic/models/patient.py`
```python
"""BRAINSAIT: FHIR Patient resource."""
from pydantic import BaseModel
from typing import List, Optional

class ContactPoint(BaseModel):
    system: str  # "phone", "email"
    value: str

class Address(BaseModel):
    line: str
    city: str
    state: str
    postalCode: str
    country: str

class Patient(BaseModel):
    resourceType: str = "Patient"
    id: str
    name: str
    gender: str  # "male", "female", "other"
    birthDate: str  # YYYY-MM-DD
    telecom: List[ContactPoint] = []
    address: List[Address] = []
```

#### `brainsait_clinic/models/medication_request.py`
```python
"""BRAINSAIT: FHIR MedicationRequest (Prescription)."""
from pydantic import BaseModel

class MedicationRequest(BaseModel):
    resourceType: str = "MedicationRequest"
    id: str
    patient_id: str
    medication_code: str  # SNOMED-CT
    dosage: str  # "100mg"
    frequency: str  # "once daily"
    duration_days: int
    status: str  # "active", "completed", "cancelled"
    created_at: str
```

#### `brainsait_clinic/models/observation.py`
```python
"""BRAINSAIT: FHIR Observation (lab/vitals)."""
from pydantic import BaseModel

class Observation(BaseModel):
    resourceType: str = "Observation"
    id: str
    patient_id: str
    code: str  # LOINC code (e.g., "2345-7" for glucose)
    value: float
    unit: str  # "mg/dL", "mmol/L", etc.
    reference_range: dict  # {"low": 70, "high": 100}
    status: str  # "final", "preliminary"
    timestamp: str
```

### 3️⃣ Remaining Agents

#### `brainsait_clinic/agents/nurselinc.py`
```python
"""BRAINSAIT: Nursing workflows (vitals, triage)."""
from brainsait_clinic.agents.base_agent import BaseAgent, EventType, DomainEvent

class NurseLinc(BaseAgent):
    def initialize(self):
        self.event_bus.subscribe(EventType.APPOINTMENT_SCHEDULED, self._on_appointment)
    
    async def handle_event(self, event: DomainEvent):
        if event.event_type == EventType.APPOINTMENT_SCHEDULED:
            await self._on_appointment(event)
    
    async def _on_appointment(self, event: DomainEvent):
        # Prepare patient for appointment, check vitals
        pass
    
    def record_vitals(self, patient_id, vitals, user_id):
        """Record blood pressure, temperature, etc."""
        # Emit VITALS_RECORDED event
        pass
```

#### `brainsait_clinic/agents/lablinc.py`
```python
"""BRAINSAIT: Lab order processing + result handling."""
from brainsait_clinic.agents.base_agent import BaseAgent, EventType

class LabLinc(BaseAgent):
    def initialize(self):
        self.event_bus.subscribe(EventType.LAB_ORDER_PLACED, self._on_order)
    
    async def handle_event(self, event: DomainEvent):
        if event.event_type == EventType.LAB_ORDER_PLACED:
            await self._on_order(event)
    
    async def _on_order(self, event: DomainEvent):
        # Process lab order, generate barcode, track sample
        pass
    
    def submit_result(self, order_id, test_code, result, user_id):
        """Submit lab result → emit LAB_RESULT_RECEIVED."""
        pass
```

#### `brainsait_clinic/agents/radiolinc.py`
```python
"""BRAINSAIT: Radiology order + image management."""
from brainsait_clinic.agents.base_agent import BaseAgent

class RadioLinc(BaseAgent):
    def initialize(self):
        self.event_bus.subscribe(EventType.RADIO_ORDER_PLACED, self._on_order)
    
    async def handle_event(self, event):
        pass
    
    def upload_dicom(self, order_id, dicom_file, user_id):
        """Upload DICOM image + generate report link."""
        pass
```

#### `brainsait_clinic/agents/adminlinc.py`
```python
"""BRAINSAIT: Administrative workflows (scheduling, billing)."""
from brainsait_clinic.agents.base_agent import BaseAgent

class AdminLinc(BaseAgent):
    def initialize(self):
        pass
    
    def schedule_appointment(self, patient_id, practitioner_id, date, user_id):
        """Schedule appointment → emit APPOINTMENT_SCHEDULED."""
        pass
```

### 4️⃣ UI Modules (Enhanced)

#### `brainsait_clinic/ui/modules/base.py`
```python
"""BRAINSAIT: Enhanced ClinicModule with agent integration."""
import tkinter as tk
from brainsait_clinic.agents.base_agent import BaseAgent

class ClinicModule(tk.Toplevel):
    def __init__(self, parent, agent: BaseAgent):
        super().__init__(parent)
        self.agent = agent
        self._build_ui()
    
    def _build_ui(self):
        # Build module-specific UI
        pass
```

#### `brainsait_clinic/ui/modules/doctorlinc.py`
```python
"""DoctorLinc UI - prescription creation, CDS alerts."""
from brainsait_clinic.ui.modules.base import ClinicModule

class DoctorUi(ClinicModule):
    def _build_ui(self):
        # Search patients
        # Display CDS alerts
        # Prescription form
        # Lab order interface
        pass
```

### 5️⃣ API Routes

#### `brainsait_clinic/api/routes/patients.py`
```python
"""BRAINSAIT: Patient CRUD endpoints."""
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/patients", tags=["patients"])

@router.post("/")
async def create_patient(data, user_id=Depends(get_user_id)):
    # Create + audit
    pass

@router.get("/{patient_id}")
async def get_patient(patient_id, user_id=Depends(get_user_id)):
    # Retrieve + audit
    pass
```

#### `brainsait_clinic/api/routes/prescriptions.py`
```python
"""BRAINSAIT: Prescription endpoints."""
from fastapi import APIRouter

router = APIRouter(prefix="/prescriptions", tags=["prescriptions"])

@router.post("/")
async def create_prescription(data):
    # Calls doctorlinc_agent.create_prescription()
    pass
```

#### `brainsait_clinic/api/routes/observations.py`
```python
"""BRAINSAIT: Lab/vital observations."""
from fastapi import APIRouter

router = APIRouter(prefix="/observations", tags=["observations"])

@router.post("/")
async def create_observation(data):
    # Record vital or lab value
    # Emit OBSERVATION_RECORDED event
    pass
```

### 6️⃣ Utilities

#### `brainsait_clinic/utils/fhir_validator.py`
```python
"""BRAINSAIT: FHIR R4 validation."""
from fhir.resources import Patient as FhirPatient

def validate_patient(data: dict) -> bool:
    try:
        FhirPatient(**data)
        return True
    except Exception:
        return False
```

#### `brainsait_clinic/utils/logger.py`
```python
"""BRAINSAIT: Structured logging + audit."""
import logging
import json

def setup_logging(level="INFO"):
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
```

---

## 🔄 Database Migrations (Alembic)

### `alembic/versions/001_initial_schema.py`
```python
"""BRAINSAIT: Initial schema migration."""

def upgrade():
    op.create_table(
        'patients',
        sa.Column('id', sa.String, primary_key=True),
        sa.Column('name', sa.String),
        sa.Column('gender', sa.String),
        sa.Column('created_at', sa.DateTime),
        sa.Column('created_by', sa.String),
    )
    
    op.create_table(
        'prescriptions',
        sa.Column('id', sa.String, primary_key=True),
        sa.Column('patient_id', sa.String, sa.ForeignKey('patients.id')),
        sa.Column('medication_code', sa.String),
        sa.Column('status', sa.String),
    )
    
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.String, primary_key=True),
        sa.Column('event_type', sa.String, index=True),
        sa.Column('user_id', sa.String, index=True),
        sa.Column('resource_id', sa.String, index=True),
        sa.Column('timestamp', sa.DateTime, index=True),
    )

def downgrade():
    op.drop_table('audit_logs')
    op.drop_table('prescriptions')
    op.drop_table('patients')
```

---

## 🧪 Test Examples

### `tests/test_agents.py`
```python
"""BRAINSAIT: Test agent workflows."""
import pytest
from brainsait_clinic.agents.doctorlinc import DoctorLinc

@pytest.mark.asyncio
async def test_prescription_creation():
    doctor = DoctorLinc("doctorlinc", "DoctorLinc", event_bus, audit_logger)
    rx = doctor.create_prescription(
        patient_id="p1",
        medication_code="SNOMED:123",
        dosage="100mg",
        frequency="daily",
        duration_days=30,
        user_id="dr1"
    )
    assert rx["status"] == "pending"
```

---

## ✅ Implementation Order

1. **Database**: `db/base.py` → `db/patients.py` → migrations
2. **Models**: FHIR models (patient, observation, medication_request)
3. **Agents**: DoctorLinc, PharmaLinc, remaining agents
4. **API**: FastAPI routes for CRUD + events
5. **UI**: Tkinter modules integrated with agents
6. **Webhooks**: n8n/Coolify dispatcher + receivers
7. **Tests**: Unit + integration tests
8. **Deployment**: Docker build & Kubernetes manifests

---

## 🚀 After Implementation

```bash
# Initialize DB
alembic upgrade head

# Run tests
pytest -v

# Start API
python -m uvicorn brainsait_clinic.api.app:app --reload

# Start UI
python -m brainsait_clinic.ui.dashboard

# Deploy
docker-compose up -d
```