"""View-model helpers for the BrainSAIT Clinic UI.

These functions provide structured dictionaries that can be rendered by the
Jinja templates. They are intentionally thin so that, once the database layer
is fully implemented, the internals can be swapped to pull live data from
SQLAlchemy repositories without having to rework the templates.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import Dict, List, Optional

from brainsait_agents_and_events import AgentRegistry


@dataclass
class AgentSummary:
    agent_id: str
    display_name: str
    role: str
    capabilities: List[str]
    status: str
    gradient: str
    icon: str


@lru_cache(maxsize=2)
def get_language_pack(language: str) -> Dict[str, str]:
    """Return localized labels for Arabic/English UI text."""
    language = (language or "en").lower()
    if language.startswith("ar"):
        return {
            "dashboard": "لوحة التحكم",
            "active_patients": "المرضى الحاليون",
            "pending_tasks": "المهام المعلقة",
            "recent_events": "أحدث الأحداث",
            "agent_orchestra": "شبكة BrainSAIT الذكية",
            "chat_intelligence": "مساعد العيادة",
            "view_dashboard": "عرض لوحة التحكم",
            "view_agents": "عرض الوكلاء",
            "view_chat": "فتح المحادثة",
            "language_toggle": "English",
            "last_sync": "آخر مزامنة",
            "patients_waiting": "مرضى بانتظار المراجعة",
            "financial_health": "المؤشرات المالية",
            "compliance": "الامتثال و الأمان",
            "agent_specialist": "الوكيل المختص",
            "open_chat": "فتح المحادثة",
            "open_dashboard": "فتح لوحة التحكم",
            "open_agents": "فتح لوحة الوكلاء",
        }
    return {
        "dashboard": "Clinic Command",
        "active_patients": "Active Patients",
        "pending_tasks": "Pending Tasks",
        "recent_events": "Latest Signals",
        "agent_orchestra": "BrainSAIT Agent Network",
        "chat_intelligence": "Clinic Copilot",
        "view_dashboard": "Dashboard",
        "view_agents": "Agents",
        "view_chat": "Chat",
        "language_toggle": "العربية",
        "last_sync": "Last Synced",
        "patients_waiting": "Patients Awaiting",
        "financial_health": "Financial Health",
        "compliance": "Compliance & Security",
        "agent_specialist": "Specialist",
        "open_chat": "Open Chat",
        "open_dashboard": "Open Dashboard",
        "open_agents": "Agent Console",
    }


def get_chat_templates(language: str = "en") -> List[Dict[str, str]]:
    """Templates for the chat assistant sidebar."""
    packs = get_language_pack(language)
    return [
        {
            "id": "clinical_intake",
            "emoji": "🩺",
            "title": "جلسة استقبال" if language.startswith("ar") else "Clinical Intake",
            "description": (
                "توجيه الطبيب خلال خطة استقبال المريض" if language.startswith("ar")
                else "Guide the provider through a structured intake workflow"
            ),
            "tier": "premium",
            "gradient": "from-orange-500 to-amber-500",
        },
        {
            "id": "discharge",
            "emoji": "🚑",
            "title": "خطة خروج" if language.startswith("ar") else "Discharge Summary",
            "description": (
                "تحضير تعليمات خروج مخصصة" if language.startswith("ar")
                else "Produce personalized discharge instructions"
            ),
            "tier": "standard",
            "gradient": "from-slate-700 to-slate-600",
        },
        {
            "id": "prior_auth",
            "emoji": "📄",
            "title": "تفويض تأمين" if language.startswith("ar") else "Prior Authorization",
            "description": (
                "تجهيز طلب NPHIES مع تنبيهات الامتثال" if language.startswith("ar")
                else "Compose an NPHIES-compliant prior authorization"
            ),
            "tier": "premium",
            "gradient": "from-orange-600 to-orange-700",
        },
        {
            "id": "patient_followup",
            "emoji": "💬",
            "title": "متابعة" if language.startswith("ar") else "Follow-up",
            "description": (
                "رسالة متابعة للمرضى عالية الخطورة" if language.startswith("ar")
                else "Craft a follow-up message for high-risk patients"
            ),
            "tier": "standard",
            "gradient": "from-slate-700 to-slate-600",
        },
    ]


def get_agent_summaries(registry: Optional[AgentRegistry]) -> List[AgentSummary]:
    """Build data cards summarizing each registered agent.

    Parameters
    ----------
    registry:
        Instance of the global AgentRegistry. When ``None`` we fall back to a
        static list so that the UI remains functional in development mode.
    """
    base_cards = [
        AgentSummary(
            agent_id="doctorlinc",
            display_name="DoctorLinc",
            role="Clinical Decisions",
            capabilities=["Prescribe", "Order Labs", "CDS Alerts"],
            status="online",
            gradient="from-orange-500 to-red-500",
            icon="🩺",
        ),
        AgentSummary(
            agent_id="nurselinc",
            display_name="NurseLinc",
            role="Care Coordination",
            capabilities=["Vitals", "Intake", "Patient Coaching"],
            status="online",
            gradient="from-orange-400 to-amber-400",
            icon="💉",
        ),
        AgentSummary(
            agent_id="pharmalinc",
            display_name="PharmaLinc",
            role="Medication Safety",
            capabilities=["Verify RX", "Track Inventory", "Dispense"],
            status="standby",
            gradient="from-slate-700 to-slate-600",
            icon="💊",
        ),
        AgentSummary(
            agent_id="lablinc",
            display_name="LabLinc",
            role="Diagnostics",
            capabilities=["Route Orders", "Track Specimens", "Publish Results"],
            status="online",
            gradient="from-orange-500 to-amber-500",
            icon="🧪",
        ),
        AgentSummary(
            agent_id="radiolinc",
            display_name="RadioLinc",
            role="Imaging",
            capabilities=["Schedule Scans", "Flag Critical", "Push PACS"],
            status="offline",
            gradient="from-slate-700 to-slate-600",
            icon="🩻",
        ),
        AgentSummary(
            agent_id="adminlinc",
            display_name="AdminLinc",
            role="Operations",
            capabilities=["Compliance", "Staffing", "Billing"],
            status="online",
            gradient="from-orange-500 to-amber-500",
            icon="📊",
        ),
        AgentSummary(
            agent_id="doctorlinc_research",
            display_name="ResearchLinc",
            role="Clinical Trials",
            capabilities=["Cohort Match", "Eligibility Alerts"],
            status="standby",
            gradient="from-slate-700 to-slate-600",
            icon="🔬",
        ),
    ]

    if not registry:
        return base_cards

    summaries = []
    registered = getattr(registry, "agents", {})
    for card in base_cards:
        if card.agent_id in registered:
            summaries.append(card)
        else:
            summaries.append(AgentSummary(**{**card.__dict__, "status": "offline"}))
    return summaries


def get_dashboard_metrics() -> Dict[str, str]:
    """Placeholder metrics displayed on the dashboard.

    These values are deterministic so that the UI can render even before the
    analytics service is online. They will be replaced with database-backed
    aggregates in the next milestone.
    """
    now = datetime.utcnow()
    return {
        "active_patients": "128",
        "pending_tasks": "42",
        "patients_waiting": "9",
        "financial_health": "+8.4% MoM",
        "compliance": "HIPAA • NPHIES",
        "last_sync": now.strftime("%Y-%m-%d %H:%M UTC"),
    }


def get_recent_events() -> List[Dict[str, str]]:
    """Return timeline cards summarizing recent agent events."""
    return [
        {
            "id": "evt_rx_001",
            "icon": "💊",
            "title": "Prescription Approved",
            "body": "PharmaLinc verified RX #RX-98342 for patient Layla." ,
            "timestamp": "2m ago",
            "status": "success",
        },
        {
            "id": "evt_lab_014",
            "icon": "🧪",
            "title": "Lab Result Flagged",
            "body": "LabLinc raised a critical alert on troponin panel.",
            "timestamp": "12m ago",
            "status": "alert",
        },
        {
            "id": "evt_ops_091",
            "icon": "📊",
            "title": "Compliance Check",
            "body": "AdminLinc completed HIPAA audit trail rotation.",
            "timestamp": "24m ago",
            "status": "info",
        },
    ]
