"""FastAPI router that powers the BrainSAIT Python-based UI."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from brainsait_agents_and_events import AgentRegistry

from .viewmodels import (
    AgentSummary,
    get_agent_summaries,
    get_chat_templates,
    get_dashboard_metrics,
    get_language_pack,
    get_recent_events,
)

router = APIRouter()


def _get_agent_registry() -> Optional[AgentRegistry]:  # pragma: no cover - injected at runtime
    try:
        from brainsait_api_app import agent_registry
    except Exception:  # pragma: no cover - safe fallback for tests
        agent_registry = None
    return agent_registry


templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))


@router.get("/", response_class=HTMLResponse)
@router.get("/dashboard", response_class=HTMLResponse)
async def ui_dashboard(
    request: Request,
    lang: Optional[str] = None,
    registry: Optional[AgentRegistry] = Depends(_get_agent_registry),
):
    language_pack = get_language_pack(lang or "en")
    metrics = get_dashboard_metrics()
    agent_cards = get_agent_summaries(registry)
    events = get_recent_events()
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "language": lang or "en",
            "labels": language_pack,
            "metrics": metrics,
            "agents": agent_cards,
            "events": events,
            "active_page": "dashboard",
            "now": datetime.utcnow(),
        },
    )


@router.get("/chat", response_class=HTMLResponse)
async def ui_chat(
    request: Request,
    lang: Optional[str] = None,
    registry: Optional[AgentRegistry] = Depends(_get_agent_registry),
):
    language_pack = get_language_pack(lang or "en")
    agent_cards = get_agent_summaries(registry)
    templates_data = get_chat_templates(lang or "en")
    return templates.TemplateResponse(
        "chat.html",
        {
            "request": request,
            "language": lang or "en",
            "labels": language_pack,
            "agents": agent_cards,
            "chat_templates": templates_data,
            "active_page": "chat",
            "now": datetime.utcnow(),
        },
    )


@router.get("/agents", response_class=HTMLResponse)
async def ui_agents(
    request: Request,
    lang: Optional[str] = None,
    registry: Optional[AgentRegistry] = Depends(_get_agent_registry),
):
    language_pack = get_language_pack(lang or "en")
    agent_cards = get_agent_summaries(registry)
    return templates.TemplateResponse(
        "agents.html",
        {
            "request": request,
            "language": lang or "en",
            "labels": language_pack,
            "agents": agent_cards,
            "active_page": "agents",
            "now": datetime.utcnow(),
        },
    )
