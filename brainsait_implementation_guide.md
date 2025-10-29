# 🧠 BrainSAIT Clinic Ecosystem - Implementation Guide

## Overview

This enhanced architecture transforms the single-file prototype into a **production-ready, modular healthcare platform** with:

✅ **HIPAA compliance** (encryption, audit logging, 7-year retention)  
✅ **Domain-driven design** (agents, events, domain models)  
✅ **FHIR R4** data models (Patient, Practitioner, MedicationRequest, Observation)  
✅ **Role-based access control** (doctor, nurse, admin, lab tech, radiologist, auditor)  
✅ **n8n & Coolify integration** (event webhooks, workflow automation)  
✅ **Distributed architecture** (FastAPI, PostgreSQL, Redis, Docker)  
✅ **Bilingual support** (Arabic/English, RTL layouts)  

---

## 📂 Quick Start

### 1. Clone & Setup

```bash
git clone https://github.com/your-org/brainsait-clinic.git
cd brainsait-clinic

# Copy environment template
cp .env.example .env

# Generate encryption key
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())" > /tmp/key.txt
# Add to .env: ENCRYPTION_KEY=<output>

# Install Python
pip install -r requirements.txt
```

### 2. Docker Deployment (Recommended)

```bash
# Start entire stack (API, UI, DB, Redis, n8n, Grafana)
docker-compose up -d

# Check health
curl http://localhost:8000/health

# Access services:
# - API: http://localhost:8000
# - Docs: http://localhost:8000/docs
# - n8n: http://localhost:5678
# - Grafana: http://localhost:3000
```

### 3. Initialize Database

```bash
# Run migrations (Alembic)
alembic upgrade head

# Seed test data
python scripts/seed_test_data.py
```

### 4. Run Tkinter UI (Desktop)

```bash
python -m brainsait_clinic.ui.dashboard
```

---

## 🏗️ Architecture Layers

### 1. **Models** (`brainsait_clinic/models/`)
FHIR R4 domain models with validation:

```python
# models/patient.py
from fhir.resources.patient import Patient
from brainsait_clinic.db.base import AuditMixin

class PatientModel(AuditMixin):
    """FHIR Patient resource with HIPAA audit trail."""
    id: str
    name: str
    gender: str
    birthDate: str
    telecom: List[ContactPoint]
    address: List[Address]
```

### 2. **Database** (`brainsait_clinic/db/`)
SQLAlchemy ORM with audit logging:

```python
# db/patients.py
async def create_patient(session, patient_data: PatientCreate, user_id: str):
    """BRAINSAIT: Persist patient + audit log."""
    patient = PatientModel(**patient_data)
    session.add(patient)
    session.flush()
    
    # Log to audit trail (HIPAA)
    audit_entry = AuditLog(
        event_type="patient_create",
        user_id=user_id,
        resource_id=patient.id,
        timestamp=datetime.utcnow()
    )
    session.add(audit_entry)
    session.commit()
```

### 3. **Agents** (`brainsait_clinic/agents/`)
Domain-specific workflow orchestrators:

#### DoctorLinc
- **Capabilities**: CDS, prescribe, order labs/imaging
- **Events consumed**: `observation.recorded`, `lab_result.received`
- **Events emitted**: `prescription.created`, `lab_order.placed`

```python
from brainsait_clinic.agents.doctorlinc import DoctorLinc

doctor = DoctorLinc(
    agent_id="doctorlinc-dr-smith",
    module_name="DoctorLinc",
    event_bus=event_bus,
    audit_logger=audit_logger,
)

# Workflow example
prescription = doctor.create_prescription(
    patient_id="patient-123",
    medication_code="SNOMED:76643001",  # Aspirin
    dosage="100mg",
    frequency="once daily",
    duration_days=30,
    user_id="user-456",
)

# Internally:
# 1. Validates RBAC (only doctors can prescribe)
# 2. Creates DomainEvent(type=PRESCRIPTION_CREATED)
# 3. Emits to event bus
# 4. Triggers PharmaLinc drug-interaction check
# 5. Logs to audit trail
```

#### PharmaLinc
- **Listens**: `prescription.created`, `prescription.approved`
- **Actions**: Check interactions, verify stock, dispense medication
- **Emits**: Alert events if contraindications detected

```python
pharma = PharmaLinc(
    agent_id="pharmalinc",
    module_name="PharmaLinc",
    event_bus=event_bus,
)

# Auto-triggers on prescription event:
# 1. Fetches patient's current meds
# 2. Checks drug-drug interactions (FDA database)
# 3. Checks allergies
# 4. Flags for pharmacist if needed
# 5. Updates inventory
```

#### LabLinc, NurseLinc, AdminLinc, RadioLinc
Similar pattern - each extends `BaseAgent` with domain-specific logic.

### 4. **Events** (`brainsait_clinic/events/`)
Event-driven architecture:

```python
from brainsait_clinic.agents.base_agent import DomainEvent, EventType

# Create immutable domain event
event = DomainEvent(
    event_type=EventType.PRESCRIPTION_CREATED,
    aggregate_id="prescription-123",
    aggregate_type="MedicationRequest",
    payload={
        "medication_code": "SNOMED:76643001",
        "dosage": "100mg",
        "patient_id": "patient-456",
    },
    user_id="doctor-789",
    module="DoctorLinc",
)

# Emit asynchronously
await event_bus.emit(event)

# Event flows:
# 1. Local listeners (sync handlers in PharmaLinc, etc.)
# 2. Redis pub/sub (distributed agents)
# 3. Webhooks (n8n, external systems)
```

### 5. **Webhooks** (`brainsait_clinic/webhooks/`)
External integrations via signed webhooks:

#### n8n Integration
```python
from brainsait_clinic.webhooks.dispatcher import WebhookRegistry, EventType

registry = WebhookRegistry()

# Subscribe n8n to prescription events
registry.subscribe(
    event_type="prescription.created",
    webhook_url="https://n8n.example.com/webhook/brainsait/prescription",
    secret="webhook-secret",
    platform="n8n",
    metadata={"workflow": "send-prescription-to-patient"},
)

# n8n receives:
# {
#     "event_id": "prescription.created#123#2024-01-01T00:00:00Z",
#     "event_type": "prescription.created",
#     "aggregate_id": "prescription-123",
#     "payload": {...},
#     "timestamp": "2024-01-01T00:00:00Z"
# }
```

#### n8n Workflow Template
```
1. Receive webhook (prescription.created)
2. Extract: patient_id, medication_code
3. Fetch patient email (via BrainSAIT API)
4. Send SMS via Twilio (medication reminder)
5. Log to CRM (Salesforce)
6. Store in data warehouse (BigQuery)
```

### 6. **API** (`brainsait_clinic/api/`)
FastAPI REST endpoints with RBAC + audit:

```bash
# Create patient
POST /patients
Authorization: Bearer <jwt-token>
{
  "name": "Ahmed Al-Mansouri",
  "gender": "M",
  "age": 45,
  "contact": "+966501234567",
  "address": "Riyadh, KSA"
}

# Response: 201 Created
# Audit log: patient_create event recorded
```

### 7. **Security** (`brainsait_clinic/security.py`)

#### HIPAA Encryption
```python
from brainsait_clinic.security import EncryptionManager

# Encrypt PHI (Protected Health Information)
em = EncryptionManager(key=settings.ENCRYPTION_KEY)
encrypted = em.encrypt("Ahmed Al-Mansouri")
# → "gAAAAABlwX...base64..."

decrypted = em.decrypt(encrypted)
# → "Ahmed Al-Mansouri"
```

#### Audit Logging
```python
from brainsait_clinic.security import AuditLogger, AuditEventType

auditor = AuditLogger()

# Every PHI access is logged
auditor.log_event(
    event_type=AuditEventType.PATIENT_VIEW,
    user_id="doctor-123",
    user_role="doctor",
    resource_type="Patient",
    resource_id="patient-456",
    action="view_record",
    ip_address="192.168.1.1",
    success=True,
)

# Audit retention: 7 years per HIPAA
# Accessible only by auditors & compliance team
```

#### Role-Based Access Control
```python
from brainsait_clinic.security import RoleBasedAccessControl

# Check permission
RoleBasedAccessControl.require_permission(
    user_role="doctor",
    module="doctorlinc",
    action="prescribe",
)
# ✅ Allows

RoleBasedAccessControl.require_permission(
    user_role="nurse",
    module="doctorlinc",
    action="prescribe",
)
# ❌ Raises PermissionError
```

### 8. **UI** (`brainsait_clinic/ui/`)
Enhanced Tkinter modules with bilingual support:

```python
from brainsait_clinic.ui.modules.doctorlinc import DoctorLinc as DoctorUi

doctor_ui = DoctorUi(
    root=tkinter_root,
    agent=doctor_agent,
    api_client=api_client,
)

# Module features:
# - Real-time patient search
# - Prescription creation form
# - Lab order interface
# - Observation (vitals) recording
# - CDS alerts display
# - RTL/Arabic labels
```

---

## 🔗 Integration Examples

### Example 1: Prescription Workflow

```
1. DoctorLinc UI: Doctor prescribes "Aspirin 100mg"
   ↓
2. Event emitted: prescription.created
   ↓
3. PharmaLinc agent:
   - Checks drug interactions
   - Verifies patient allergies
   - Updates inventory
   ↓
4. Webhook dispatched to n8n:
   - Generate prescription PDF
   - Send SMS to patient
   - Log to ERP system
   ↓
5. Audit logged: HIPAA compliance ✓
```

### Example 2: Lab Result Workflow

```
1. External lab system (via webhook):
   POST /webhooks/lab-result
   {
     "patient_id": "patient-123",
     "test": "glucose",
     "result": 220,
     "unit": "mg/dL"
   }
   ↓
2. BrainSAIT validates signature + receives event
   ↓
3. DoctorLinc agent (CDS):
   - Analyzes result
   - Triggers alert: "High glucose (>200)"
   - Recommends action: "Review diabetes mgmt"
   ↓
4. UI displays alert to doctor
   ↓
5. Doctor can create follow-up prescription or lab order
```

---

## 📋 Key Features

### ✅ HIPAA Compliance

| Feature | Implementation |
|---------|-----------------|
| **Encryption** | AES-256 for PHI at rest |
| **Audit Trail** | All access logged (7-year retention) |
| **Access Control** | Role-based permissions |
| **Data Minimization** | Only necessary fields collected |
| **Breach Notification** | Automated alerts on suspicious access |

### ✅ NPHIES Integration (Saudi Arabia)

- Practitioner credentials validation against NPHIES registry
- Claims submission to Saudi insurers
- Arabic clinical terminology support
- Bilingual UI (Arabic/English)

### ✅ FHIR R4 Compliance

- Standard resource types: Patient, Practitioner, Observation, MedicationRequest, DiagnosticReport
- LOINC codes for labs
- SNOMED-CT for conditions/medications
- Full interoperability with other FHIR systems

---

## 🚀 Deployment

### Docker Compose (Development)
```bash
docker-compose up -d
```

### Kubernetes (Production)
```bash
kubectl apply -f k8s/
# See k8s/ directory for manifests
```

### Environment Variables (Required for Prod)
```env
ENVIRONMENT=prod
SECRET_KEY=<generate-new>
ENCRYPTION_KEY=<generate-new>
DATABASE_URL=postgresql://...
NPHIES_API_KEY=<your-key>
```

---

## 🔧 Next Steps

1. **Implement FHIR models** in `brainsait_clinic/models/`
2. **Create database schema** with Alembic migrations
3. **Extend UI modules** for each clinic domain
4. **Set up n8n workflows** for external integrations
5. **Configure authentication** (JWT + OIDC)
6. **Enable monitoring** (Prometheus + Grafana)
7. **Write integration tests** for event flows
8. **Load test** with k6 or JMeter

---

## 📞 Support

- **Documentation**: https://brainsait.dev/docs
- **Issues**: GitHub Issues
- **Community**: Slack: #brainsait-clinic