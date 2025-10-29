# 🏗️ BrainSAIT Clinic Ecosystem - Architecture & Data Flow

## 🎯 System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                     BRAINSAIT CLINIC ECOSYSTEM                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    PRESENTATION LAYER                        │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────────┐    │  │
│  │  │   Tkinter    │  │   FastAPI    │  │   n8n/Zapier   │    │  │
│  │  │   UI (Qt)    │  │   REST API   │  │   Workflows    │    │  │
│  │  └──────────────┘  └──────────────┘  └────────────────┘    │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              ▲                                       │
│                              │                                       │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    AGENT LAYER (DDD)                         │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │  │
│  │  │ DoctorLinc│ │ NurseLinc │ │ LabLinc │ │PharmaLinc│       │  │
│  │  │ (CDS)    │ │(Triage)  │ │ (Orders)│ │(Dispense)│       │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘       │  │
│  │  ┌──────────┐ ┌──────────┐                                  │  │
│  │  │ RadioLinc │ │ AdminLinc │                                │  │
│  │  │(Imaging) │ │(Schedule) │                                │  │
│  │  └──────────┘ └──────────┘                                  │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              ▲                                       │
│                              │                                       │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                  EVENT BUS & ORCHESTRATION                   │  │
│  │  ┌────────────────────────────────────────────────────────┐ │  │
│  │  │  EventBus (local + Redis pub/sub + webhooks)         │ │  │
│  │  │  - prescription.created                              │ │  │
│  │  │  - observation.recorded                              │ │  │
│  │  │  - lab_result.received                               │ │  │
│  │  └────────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              ▲                                       │
│                              │                                       │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    DOMAIN LAYER (FHIR R4)                    │  │
│  │  Models: Patient | Practitioner | MedicationRequest | ...   │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              ▲                                       │
│                              │                                       │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    PERSISTENCE & SECURITY                    │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐   │  │
│  │  │ PostgreSQL   │  │ Redis Cache  │  │ Audit Logs      │   │  │
│  │  │ (Patient,Rx) │  │ (Events)     │  │ (HIPAA: 7 yr)   │   │  │
│  │  └──────────────┘  └──────────────┘  └─────────────────┘   │  │
│  │                                                              │  │
│  │  Security: AES-256 encryption | RBAC | Audit logging       │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    EXTERNAL INTEGRATIONS                     │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐   │  │
│  │  │ n8n Workflows│  │ Coolify Ops  │  │ Lab Systems     │   │  │
│  │  │(Automation) │  │(Monitoring)  │  │(DICOM, Hl7)    │   │  │
│  │  └──────────────┘  └──────────────┘  └─────────────────┘   │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │              OBSERVABILITY & COMPLIANCE                      │  │
│  │  Prometheus | Grafana | Loki | Sentry | HIPAA Audit        │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Prescription Workflow (Complete Data Flow)

```
┌─────────────┐
│   DOCTOR    │ Opens DoctorLinc UI
│   Dashboard │ Selects patient "Ahmed"
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────┐
│  DoctorLinc Agent                   │
│  ├─ RBAC Check: doctor.prescribe ✓ │
│  ├─ CDS: Check alerts for patient  │
│  └─ UI form: Medication + Dosage   │
└──────┬──────────────────────────────┘
       │ physician clicks "Create Prescription"
       ▼
┌─────────────────────────────────────────────────┐
│  Event: prescription.created                    │
│  {                                              │
│    event_id: "prescription.created#rx-123#..." │
│    patient_id: "patient-123"                    │
│    medication: "SNOMED:76643001" (Aspirin)    │
│    dosage: "100mg"                              │
│    user_id: "doctor-456"                        │
│    timestamp: "2024-01-01T10:00:00Z"           │
│  }                                              │
└──────┬──────────────────────────────────────────┘
       │
       ├─────────────────────────┬──────────────────────┬─────────────────┐
       │                         │                      │                 │
       ▼                         ▼                      ▼                 ▼
  ┌────────────┐         ┌──────────────┐    ┌──────────────┐    ┌─────────────┐
  │ Event Bus  │         │ Audit Logger │    │ Redux Cache  │    │  n8n Hook   │
  │ (local)    │         │              │    │  (Redis)     │    │  Dispatcher │
  └────────────┘         └──────────────┘    └──────────────┘    └─────────────┘
       │                  (Log to DB)        (Cache event)       (Queue webhook)
       │
       ▼
  ┌──────────────────────────────────────┐
  │  PharmaLinc Agent (auto-triggered)   │
  │  ├─ Fetch patient med history        │
  │  ├─ Check drug-drug interactions     │
  │  │  └─ Warfarin + Aspirin? ❌ ALERT │
  │  ├─ Check allergies                  │
  │  ├─ Verify inventory                 │
  │  └─ Update prescription status       │
  └──────┬───────────────────────────────┘
         │
         ▼ (if interaction detected)
  ┌──────────────────────────────────────┐
  │  Event: interaction_alert            │
  │  └─ Emit back to UI (red banner)     │
  │     "⚠️ Warfarin interaction risk"   │
  └──────────────────────────────────────┘
         │
         ├─ Pharmacist reviews
         │
         ▼
  ┌──────────────────────────────────────┐
  │  Event: prescription.approved        │
  │  (pharmacist manually approves)      │
  └──────┬───────────────────────────────┘
         │
         ▼
  ┌──────────────────────────────────────┐
  │  n8n Workflow Triggered              │
  │  1. Generate prescription PDF        │
  │  2. Send SMS to patient:             │
  │     "Your Rx is ready. Pick up at... │
  │  3. Log to ERP/Billing               │
  │  4. Update CRM                       │
  └──────────────────────────────────────┘
         │
         ▼
  ┌──────────────────────────────────────┐
  │  Audit Log Entry (HIPAA)             │
  │  {                                   │
  │    timestamp: 2024-01-01T10:00:00Z   │
  │    event: "prescription_created"     │
  │    user_id: "doctor-456"             │
  │    user_role: "doctor"               │
  │    resource_id: "rx-123"             │
  │    action: "create"                  │
  │    success: true                     │
  │  }  ← 7-year retention (HIPAA)      │
  └──────────────────────────────────────┘
```

---

## 🔄 Lab Result Workflow (External → BrainSAIT)

```
┌─────────────────────────┐
│ External Lab System     │
│ (Lab automation, DICOM) │
└──────────┬──────────────┘
           │
           │ Webhook POST
           │ /webhooks/lab-result
           │
           ▼
┌────────────────────────────────────────┐
│  BrainSAIT API                         │
│  (WebhookReceiver)                     │
│  1. Verify HMAC-SHA256 signature       │
│  2. Check timestamp freshness          │
│  3. Parse payload                      │
└──────┬─────────────────────────────────┘
       │
       ▼
┌────────────────────────────────────────┐
│  Event: observation.recorded           │
│  {                                     │
│    test_name: "glucose"                │
│    value: 220                          │
│    unit: "mg/dL"                       │
│    reference_range: {low: 70, high:100}│
│    patient_id: "patient-123"           │
│  }                                     │
└──────┬─────────────────────────────────┘
       │
       ▼
┌────────────────────────────────────────┐
│  DoctorLinc Agent (CDS)                │
│                                        │
│  ✓ Is value abnormal?                 │
│    220 > 100 (reference high) → YES   │
│                                        │
│  ✓ Is patient diabetic?                │
│    (fetch from patient record)         │
│                                        │
│  ✓ Emit alert:                        │
│    severity: "warning"                 │
│    message: "High glucose (>200)"      │
│    recommendation: "Review DM mgmt"    │
└──────┬─────────────────────────────────┘
       │
       ├─────────────────┬─────────────────────┐
       │                 │                     │
       ▼                 ▼                     ▼
  ┌─────────┐       ┌──────────┐         ┌──────────┐
  │ UI Alert│       │ Event Bus│         │ Audit    │
  │(Doctor) │       │(Log)     │         │ Log      │
  └─────────┘       └──────────┘         └──────────┘
       │
       ▼ (doctor acts)
  ┌──────────────────────────────┐
  │  Doctor creates follow-up:   │
  │  - New prescription, OR       │
  │  - Order additional labs      │
  │  - Schedule appointment       │
  └──────────────────────────────┘
```

---

## 🔐 Security & Audit Flow

```
┌──────────────────────────────────────────────────────┐
│         EVERY REQUEST AUDIT TRAIL                    │
└──────────────────────────────────────────────────────┘

┌─────────────┐
│  API Request│  GET /patients/patient-123
│ (JWT Token) │  Authorization: Bearer <token>
└──────┬──────┘
       │
       ▼
┌──────────────────────────────────────┐
│  Middleware: Extract User            │
│  - User ID: "doctor-456"             │
│  - User Role: "doctor"               │
│  - IP Address: "192.168.1.100"       │
└──────┬───────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│  RBAC Check                          │
│  Can "doctor" read patient record?   │
│  ✓ YES → doctor has read permission  │
└──────┬───────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│  Decrypt PHI (AES-256)               │
│  - Patient name (encrypted)          │
│  - Contact info (encrypted)          │
│  - Medical data (encrypted)          │
└──────┬───────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│  AUDIT LOG ENTRY (PostgreSQL)        │
│  {                                   │
│    timestamp: 2024-01-01T10:05:00Z  │
│    event_type: "patient_view"        │
│    user_id: "doctor-456"             │
│    user_role: "doctor"               │
│    resource_type: "Patient"          │
│    resource_id: "patient-123"        │
│    action: "view_record"             │
│    ip_address: "192.168.1.100"       │
│    success: true                     │
│  }                                   │
│                                      │
│  ← Retained 7 years (HIPAA)         │
│  ← Accessible only by auditors      │
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│  COMPLIANCE FEATURES                 │
│  ✓ All PHI encrypted at rest & transit
│  ✓ All access logged                 │
│  ✓ RBAC enforced (role check)        │
│  ✓ IP logging (breach investigation) │
│  ✓ Timestamp recorded                │
│  ✓ Success/failure tracked           │
└──────────────────────────────────────┘
```

---

## 🔗 Inter-Agent Communication

```
┌──────────────────────────────────────────────────────────────┐
│              AGENT COORDINATION VIA EVENTS                   │
└──────────────────────────────────────────────────────────────┘

DoctorLinc (Clinical)           PharmaLinc (Pharmacy)
    │                                  │
    │ Creates prescription             │
    │─────prescription.created────────>│
    │                                  │
    │                           Check drug interactions
    │                           Verify stock
    │                                  │
    │<────────interaction_alert────────│
    │                                  │
    │ Reviews alert                    │
    │ Modifies prescription            │
    │─────prescription.updated────────>│
    │                                  │
    │                           Drug OK
    │                           Dispense
    │<────────prescription.approved────│
    │                                  │

NurseLinc (Nursing)              LabLinc (Lab)
    │                                  │
    │ Records vitals                   │
    │─────vitals.recorded─────────────>│
    │ (glucose, BP)                    │
    │                           Alert if abnormal
    │<────────observation_alert────────│
    │                                  │
    │ Doctor orders labs              │
    │─────lab_order.placed───────────>│
    │                           Process order
    │                           Run tests
    │<────────lab_result.received──────│
    │                           (2-4 hours later)
    │
    │ Receive result                   │
    │ Update chart                     │
```

---

## 📡 Webhook Dispatch Pattern

```
┌──────────────────────────────────────────────┐
│  BrainSAIT Event                             │
│  (prescription.created)                      │
└──────┬───────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────────────┐
│  WebhookRegistry                             │
│  - Find all subscribed webhooks              │
│  - For "prescription.created":               │
│    ✓ n8n: https://n8n.io/webhook/rx         │
│    ✓ Zapier: https://zapier.com/api/hook   │
│    ✓ Custom: https://erp.local/api/rx       │
└──────┬───────────────────────────────────────┘
       │
       ├──────────────┬──────────────┬──────────────┐
       │              │              │              │
       ▼              ▼              ▼              ▼
  ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌──────────┐
  │ Dispatch│   │ Dispatch│   │ Dispatch│   │ Dispatch │
  │ to n8n  │   │to Zapier│   │to Custom│   │ (retry)  │
  └────┬────┘   └────┬────┘   └────┬────┘   └──────────┘
       │             │             │
       │ POST        │ POST        │ POST
       │ /webhook    │ /hook       │ /api/rx
       │ Payload:    │ Payload:    │ Payload:
       │ {event}     │ {event}     │ {event}
       │ Header:     │ Header:     │ Header:
       │ X-Sig:      │ X-Sig:      │ X-Sig:
       │ HMAC-SHA256 │ HMAC-SHA256 │ HMAC-SHA256
       │             │             │
       ▼             ▼             ▼
  ┌─────────┐   ┌─────────┐   ┌─────────┐
  │ n8n     │   │ Zapier  │   │ Custom  │
  │ Flow:   │   │ Trigger:│   │ Handler │
  │ 1.Send  │   │1. Parse │   │ 1.Verify│
  │   SMS   │   │ 2.Route │   │ 2.Store │
  │ 2.Log   │   │ 3.Log   │   │ 3.Alert │
  │   CRM   │   │   DB    │   │ 4.Audit │
  └─────────┘   └─────────┘   └─────────┘
       │             │             │
       └──────────┬──────────────┘
                  │
                  ▼
         ┌─────────────────┐
         │ Webhook Results │
         │ logged + audited│
         └─────────────────┘
```

---

## 🚀 Deployment Stages

```
┌──────────────────────────────────────────────────────────┐
│  Development                                             │
│  ├─ SQLite database                                      │
│  ├─ In-memory event bus                                  │
│  ├─ Local webhooks (ngrok)                               │
│  └─ Docker Compose (all services)                        │
└──────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────┐
│  Staging                                                 │
│  ├─ PostgreSQL database                                  │
│  ├─ Redis event bus                                      │
│  ├─ Real webhook integrations (n8n, Zapier)              │
│  └─ Docker Compose / Kubernetes (3 replicas)            │
└──────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────┐
│  Production                                              │
│  ├─ PostgreSQL (replicated, backup)                      │
│  ├─ Redis Sentinel (HA)                                  │
│  ├─ Kubernetes cluster (auto-scaling)                    │
│  ├─ CDN for static assets                                │
│  ├─ Monitoring (Prometheus, Grafana, Sentry)             │
│  ├─ Full HIPAA compliance (encryption, audit)            │
│  └─ Multi-region failover                                │
└──────────────────────────────────────────────────────────┘
```

This architecture enables **rapid iteration** during development, **reliability** in staging, and **enterprise-grade security** in production. 🎉