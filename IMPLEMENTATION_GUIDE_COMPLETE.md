# 🧠 BrainSAIT Implementation Guide - Complete Wiring & Deployment

## Phase 1: Database Setup (Week 1-2)

### 1.1 Initialize Database

```bash
# Create .env file
cp .env.example .env

# Update with your credentials
ENVIRONMENT=dev
DATABASE_URL=postgresql://brainsait:secure_pass@localhost:5432/brainsait_clinic
REDIS_URL=redis://localhost:6379/0

# Run migrations
alembic init
alembic revision --autogenerate -m "Initial schema"
alembic upgrade head
```

### 1.2 Verify Database

```python
# Check models created
from sqlalchemy import inspect
from brainsait_clinic.db.models import PatientModel, PrescriptionModel, ObservationModel

# Query test
patient = session.query(PatientModel).first()
print(f"✅ Database ready: {patient}")
```

---

## Phase 2: Agent Wiring (Week 2-3)

### 2.1 Initialize Agents

```python
from brainsait_clinic.agents.doctorlinc import DoctorLinc
from brainsait_clinic.agents.pharmalinc import PharmaLinc
from brainsait_clinic.agents.nurselinc import NurseLinc

# Initialize event bus
event_bus = EventBus(redis_client=redis_client)

# Initialize agents
doctor = DoctorLinc("doctorlinc", "DoctorLinc", event_bus)
pharma = PharmaLinc("pharmalinc", "PharmaLinc", event_bus)
nurse = NurseLinc("nurselinc", "NurseLinc", event_bus)

# Subscribe to events
event_bus.subscribe("prescription.created", pharma.verify_prescription)
event_bus.subscribe("observation.recorded", doctor.analyze_observation)
```

### 2.2 Test Workflow

```python
# Create patient
patient = PatientModel(
    fhir_id="patient-001",
    name="Ahmed Al-Khalifa",
    gender="male",
    created_by="admin"
)
session.add(patient)
session.commit()

# Create prescription via DoctorLinc
prescription = doctor.create_prescription(
    session=session,
    patient_id=patient.id,
    medication_code="SNOMED:76643001",
    medication_name="Aspirin",
    dosage="100mg",
    frequency="daily",
    duration_days=30,
    user_id="doctor-001"
)

# ✅ Event emitted → PharmaLinc receives → verifies → approves
```

---

## Phase 3: n8n Workflow Integration (Week 3-4)

### 3.1 Set Up n8n

```bash
docker-compose -f docker-compose.prod.yml up n8n

# Access: http://localhost:5678
# Create admin account
```

### 3.2 Create n8n Workflows

#### Workflow 1: Prescription → Generate PDF + Send SMS

```json
{
  "name": "Prescription Created Workflow",
  "nodes": [
    {
      "name": "Webhook Trigger",
      "type": "webhook",
      "typeVersion": 1,
      "position": [250, 300],
      "webhookId": "rx-created-webhook",
      "webhookDescription": "Triggered when prescription.created event received",
      "webhookPath": "/webhook/rx-created",
      "httpMethod": "POST"
    },
    {
      "name": "Extract Data",
      "type": "set",
      "position": [500, 300],
      "parameters": {
        "assignments": {
          "prescriptionId": "{{ $json.data.prescription_id }}",
          "patientId": "{{ $json.data.patient_id }}",
          "medication": "{{ $json.data.medication_name }}",
          "dosage": "{{ $json.data.dosage }}"
        }
      }
    },
    {
      "name": "Generate PDF",
      "type": "pdf",
      "position": [750, 300],
      "parameters": {
        "template": "prescription-template.html",
        "data": "{{ $json }}"
      }
    },
    {
      "name": "Send SMS",
      "type": "twilio",
      "position": [1000, 300],
      "parameters": {
        "phoneNumber": "{{ $json.patient_phone }}",
        "message": "Your prescription for {{ $json.medication }} is ready. Pick up at pharmacy."
      }
    },
    {
      "name": "Log to ERP",
      "type": "http",
      "position": [750, 450],
      "parameters": {
        "url": "https://erp.internal/api/prescriptions",
        "method": "POST",
        "bodyParametersJson": "{{ JSON.stringify($json) }}"
      }
    }
  ],
  "connections": {
    "Webhook Trigger": ["Extract Data"],
    "Extract Data": ["Generate PDF", "Log to ERP"],
    "Generate PDF": ["Send SMS"]
  }
}
```

#### Workflow 2: Lab Result → Doctor Alert + CDS

```json
{
  "name": "Lab Result Workflow",
  "nodes": [
    {
      "name": "Lab Webhook",
      "type": "webhook",
      "position": [250, 300],
      "webhookPath": "/webhook/lab-result"
    },
    {
      "name": "Check if Abnormal",
      "type": "if",
      "position": [500, 300],
      "condition": "{{ $json.data.interpretation === 'high' || $json.data.interpretation === 'low' }}"
    },
    {
      "name": "Send Doctor Alert",
      "type": "email",
      "position": [750, 150],
      "parameters": {
        "toEmail": "{{ $json.doctor_email }}",
        "subject": "🚨 Abnormal Lab Result: {{ $json.data.test_name }}",
        "body": "Patient {{ $json.patient_name }} has abnormal {{ $json.data.test_name }}: {{ $json.data.value }} (reference: {{ $json.data.reference_range }})"
      }
    },
    {
      "name": "Trigger CDS",
      "type": "http",
      "position": [750, 450],
      "parameters": {
        "url": "http://api:8000/cds/analyze",
        "method": "POST",
        "body": "{{ $json.data }}"
      }
    }
  ]
}
```

---

## Phase 4: API Integration (Week 4-5)

### 4.1 FastAPI Setup

```python
# brainsait_clinic/api/app.py

from fastapi import FastAPI, Depends
from brainsait_clinic.api.routes import (
    patients_router,
    prescriptions_router,
    observations_router,
    lab_orders_router,
)

app = FastAPI(title="BrainSAIT API")

# Register routes
app.include_router(patients_router)
app.include_router(prescriptions_router)
app.include_router(observations_router)
app.include_router(lab_orders_router)

@app.get("/health")
def health():
    return {"status": "ok"}

# Run: uvicorn brainsait_clinic.api.app:app --reload
```

### 4.2 Test Endpoints

```bash
# Create patient
curl -X POST http://localhost:8000/patients/ \
  -H "Content-Type: application/json" \
  -d '{
    "resourceType": "Patient",
    "id": "patient-001",
    "name": [{"given": ["Ahmed"], "family": "Al-Khalifa"}],
    "gender": "male",
    "birthDate": "1985-03-15"
  }'

# Create prescription
curl -X POST http://localhost:8000/prescriptions/ \
  -H "Authorization: Bearer <jwt-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "patientId": "patient-001",
    "medicationCode": "SNOMED:76643001",
    "medicationName": "Aspirin",
    "dosage": "100mg",
    "frequency": "daily",
    "durationDays": 30
  }'

# Record vitals
curl -X POST http://localhost:8000/observations/vitals \
  -H "Authorization: Bearer <jwt-token>" \
  -d '{
    "patient_id": "patient-001",
    "vital_type": "blood_pressure_systolic",
    "value": 145,
    "unit": "mmHg"
  }'
```

---

## Phase 5: Webhook Configuration (Week 5-6)

### 5.1 Subscribe to Events

```python
from brainsait_clinic.webhooks.dispatcher import N8nDispatcher

# In your agent initialization:
n8n_urls = {
    "prescription.created": "http://n8n:5678/webhook/rx-created",
    "lab_result.received": "http://n8n:5678/webhook/lab-result",
    "observation.recorded": "http://n8n:5678/webhook/observation",
}

for event, url in n8n_urls.items():
    webhook_registry.subscribe(event, url)
```

### 5.2 Test Webhook Delivery

```bash
# Trigger event (creates prescription)
# Event automatically dispatches to n8n

# Check n8n logs
docker-compose logs n8n | grep "webhook"

# Verify SMS sent, PDF generated, etc.
```

---

## Phase 6: HIPAA Compliance (Week 6-7)

### 6.1 Enable Encryption

```python
# brainsait_config.py
from cryptography.fernet import Fernet

# Generate key: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key())"
ENCRYPTION_KEY = b'your-key-here'  # 32 bytes base64-encoded

# Use in models
from brainsait_clinic.security import encrypt_phi, decrypt_phi

# Encrypt patient contact
patient.phone = encrypt_phi("+966501234567", key=ENCRYPTION_KEY)
session.commit()

# Decrypt when needed
phone = decrypt_phi(patient.phone, key=ENCRYPTION_KEY)
```

### 6.2 Audit Logging

```python
from brainsait_clinic.security import AuditLogger

audit_logger = AuditLogger()

# Every action is logged
audit_logger.log_event(
    event_type="patient_view",
    user_id="doctor-001",
    user_role="doctor",
    resource_type="Patient",
    resource_id="patient-001",
    action="read",
    success=True,
    ip_address="192.168.1.100"
)

# 7-year retention enforced in database
```

---

## Phase 7: Deployment (Week 7-8)

### 7.1 Docker Deployment

```bash
# Build image
docker build -f Dockerfile.prod -t brainsait:latest .

# Run with compose
docker-compose -f docker-compose.prod.yml up -d

# Check services
docker-compose -f docker-compose.prod.yml ps
```

### 7.2 Kubernetes Deployment

```bash
# Create namespace & deploy
kubectl apply -f k8s-deployment.yaml

# Verify pods
kubectl get pods -n brainsait

# Check API
kubectl port-forward svc/brainsait-api 8000:80 -n brainsait
curl http://localhost:8000/health
```

### 7.3 Monitoring

```bash
# Prometheus: http://localhost:9090
# Grafana: http://localhost:3000 (admin/admin)
# Loki logs: Query in Grafana

# Monitor metrics
# - API response time
# - Database connections
# - Event processing latency
# - Prescription workflow completion rate
```

---

## Testing Checklist

- [ ] Database migrations complete
- [ ] All agents initialize successfully
- [ ] Prescription workflow: doctor create → pharma verify → dispense
- [ ] Lab result workflow: lab submit → doctor alert → CDS triggered
- [ ] n8n workflows execute on events
- [ ] HIPAA audit logs populated
- [ ] Webhooks deliver successfully
- [ ] API endpoints respond correctly
- [ ] Docker containers healthy
- [ ] Kubernetes pods running

---

## Deployment Checklist

- [ ] Production environment variables set
- [ ] Database backed up
- [ ] Redis Sentinel configured (HA)
- [ ] SSL/TLS certificates installed
- [ ] WAF rules configured
- [ ] Monitoring dashboards created
- [ ] On-call alerting configured
- [ ] HIPAA compliance verified
- [ ] Load testing completed (k6/JMeter)
- [ ] Security audit completed

---

## Support & Troubleshooting

### Agent not receiving events
```bash
# Check Redis connection
redis-cli PING

# Check event subscription
docker-compose logs api | grep "subscribe"
```

### Webhook not delivering
```bash
# Check webhook logs
docker-compose logs n8n | grep "error"

# Verify signature
# webhook receiver validates: HMAC-SHA256(payload, secret)
```

### Database performance
```sql
-- Check slow queries
SELECT * FROM pg_stat_statements ORDER BY mean_exec_time DESC;

-- Add indexes
CREATE INDEX idx_prescriptions_patient_status ON prescriptions(patient_id, status);
```

---

## Next Steps

1. **Week 9-10**: Extend UI with React components
2. **Week 11**: Load testing with k6/JMeter
3. **Week 12**: Production go-live & monitoring

🚀 **Ready to deploy!**
