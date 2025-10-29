"""
BRAINSAIT: Webhook dispatcher for n8n, Coolify, and custom integrations.
Enables event-driven workflows outside the main app (e.g., email alerts, SMS, CRM sync).
"""
import logging
import json
import asyncio
from typing import Any, Dict, Optional, Callable
from datetime import datetime
import httpx

from brainsait_clinic.agents.base_agent import DomainEvent
from brainsait_clinic.security import WebhookSigner
from brainsait_clinic.config import settings

logger = logging.getLogger(__name__)


class WebhookDispatcher:
    """
    BRAINSAIT: Dispatch domain events to external systems via HTTP webhooks.
    
    Supported platforms:
    - n8n (workflow automation)
    - Coolify (deployment/monitoring)
    - Zapier (integration automation)
    - Custom REST APIs
    
    Security:
    - HMAC-SHA256 signature verification
    - Retry with exponential backoff
    - Request/response audit logging
    """
    
    def __init__(self, timeout_seconds: int = 30):
        self.timeout = timeout_seconds
        self.client = httpx.AsyncClient(timeout=timeout_seconds)
    
    async def dispatch(
        self,
        event: DomainEvent,
        webhook_url: str,
        secret: str,
        retry_count: int = 3,
    ) -> bool:
        """
        Dispatch event to webhook URL with retry logic.
        
        BRAINSAIT: Performs:
        1. Sign payload with HMAC-SHA256
        2. POST to webhook URL
        3. Retry on failure (exponential backoff)
        4. Audit request/response
        """
        payload = event.to_dict()
        timestamp = datetime.utcnow().isoformat()
        signature = WebhookSigner.sign_webhook(payload, secret, timestamp)
        
        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Signature": signature,
            "X-Webhook-Timestamp": timestamp,
            "X-Event-Type": event.event_type.value,
            "X-Aggregate-ID": event.aggregate_id,
        }
        
        for attempt in range(retry_count):
            try:
                logger.info(
                    f"[Webhook] Dispatching {event.event_type.value} "
                    f"to {webhook_url} (attempt {attempt+1}/{retry_count})"
                )
                
                response = await self.client.post(
                    webhook_url,
                    json=payload,
                    headers=headers,
                )
                
                response.raise_for_status()
                
                logger.info(
                    f"[Webhook] Success {response.status_code}: "
                    f"{event.event_type.value} → {webhook_url}"
                )
                
                return True
                
            except httpx.HTTPError as e:
                logger.error(
                    f"[Webhook] HTTP error (attempt {attempt+1}): {e}"
                )
                
                if attempt < retry_count - 1:
                    backoff = 2 ** attempt  # Exponential: 1s, 2s, 4s
                    logger.info(f"[Webhook] Retrying in {backoff}s...")
                    await asyncio.sleep(backoff)
                else:
                    logger.error(
                        f"[Webhook] Max retries exceeded for {webhook_url}"
                    )
                    return False
            
            except Exception as e:
                logger.error(f"[Webhook] Unexpected error: {e}")
                return False
        
        return False


class N8nWebhookDispatcher(WebhookDispatcher):
    """BRAINSAIT: Specialized dispatcher for n8n workflow triggers."""
    
    def __init__(self, n8n_webhook_url: Optional[str] = None):
        super().__init__()
        self.n8n_url = n8n_webhook_url or settings.N8N_WEBHOOK_URL
    
    async def dispatch_to_n8n(self, event: DomainEvent) -> bool:
        """
        Dispatch event to n8n webhook.
        
        Example n8n flow:
        1. Receive prescription_created event
        2. Extract patient email
        3. Send SMS alert via Twilio
        4. Log to CRM
        5. Store in data warehouse
        """
        if not self.n8n_url:
            logger.warning("[n8n] No webhook URL configured")
            return False
        
        return await self.dispatch(
            event=event,
            webhook_url=self.n8n_url,
            secret=settings.WEBHOOK_SECRET,
        )


class CoolifyWebhookDispatcher(WebhookDispatcher):
    """BRAINSAIT: Specialized dispatcher for Coolify monitoring/deployments."""
    
    def __init__(self, coolify_api_key: Optional[str] = None):
        super().__init__()
        self.api_key = coolify_api_key or settings.COOLIFY_API_KEY
    
    async def dispatch_to_coolify(self, event: DomainEvent) -> bool:
        """
        Dispatch event to Coolify API.
        
        Use case: Monitor system health, trigger auto-scaling on high load.
        Example: If many lab_order events, scale LabLinc service.
        """
        if not self.api_key:
            logger.warning("[Coolify] No API key configured")
            return False
        
        # Coolify API endpoint (example)
        coolify_url = "https://coolify.io/api/v1/events"
        
        payload = event.to_dict()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        try:
            response = await self.client.post(
                coolify_url,
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            logger.info(f"[Coolify] Event logged: {event.event_type.value}")
            return True
        except Exception as e:
            logger.error(f"[Coolify] Dispatch failed: {e}")
            return False


class WebhookRegistry:
    """
    BRAINSAIT: Manage webhook subscriptions and routing.
    
    Example:
        registry = WebhookRegistry()
        registry.subscribe(
            event_type=EventType.PRESCRIPTION_CREATED,
            webhook_url="https://n8n.example.com/webhook/prescription",
            secret="webhook-secret",
            platform="n8n"
        )
    """
    
    def __init__(self):
        self.subscriptions: Dict[str, list] = {}  # event_type → [webhooks]
        self.dispatchers = {
            "n8n": N8nWebhookDispatcher(),
            "coolify": CoolifyWebhookDispatcher(),
            "http": WebhookDispatcher(),
        }
    
    def subscribe(
        self,
        event_type: str,
        webhook_url: str,
        secret: str,
        platform: str = "http",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Register webhook for event type."""
        if event_type not in self.subscriptions:
            self.subscriptions[event_type] = []
        
        self.subscriptions[event_type].append({
            "url": webhook_url,
            "secret": secret,
            "platform": platform,
            "metadata": metadata or {},
            "created_at": datetime.utcnow().isoformat(),
        })
        
        logger.info(
            f"[WebhookRegistry] Subscribed {platform} to {event_type}"
        )
    
    async def dispatch_all(self, event: DomainEvent) -> Dict[str, bool]:
        """Dispatch event to all subscribed webhooks."""
        event_type = event.event_type.value
        webhooks = self.subscriptions.get(event_type, [])
        
        results = {}
        
        for webhook in webhooks:
            dispatcher = self.dispatchers.get(webhook["platform"])
            if not dispatcher:
                logger.warning(f"Unknown platform: {webhook['platform']}")
                continue
            
            key = f"{webhook['platform']}:{webhook['url']}"
            results[key] = await dispatcher.dispatch(
                event=event,
                webhook_url=webhook["url"],
                secret=webhook["secret"],
            )
        
        return results


# ==================== WEBHOOK SERVER ROUTES ====================

class WebhookReceiver:
    """
    BRAINSAIT: Receive webhooks from external systems.
    
    Example: Receive lab result from external lab automation system.
    """
    
    def __init__(self, registry: WebhookRegistry):
        self.registry = registry
    
    async def receive_lab_result(
        self,
        payload: Dict[str, Any],
        signature: str,
        timestamp: str,
    ) -> bool:
        """
        Receive lab result from external system (e.g., lab info system).
        
        BRAINSAIT: Verify webhook, create domain event, dispatch to agents.
        """
        # Verify signature
        is_valid = WebhookSigner.verify_webhook(
            payload=payload,
            signature=signature,
            secret=settings.WEBHOOK_SECRET,
            timestamp=timestamp,
        )
        
        if not is_valid:
            logger.error("[WebhookReceiver] Invalid signature")
            return False
        
        # Parse payload
        lab_result = payload.get("lab_result", {})
        patient_id = lab_result.get("patient_id")
        test_name = lab_result.get("test_name")
        result = lab_result.get("result")
        
        logger.info(f"[WebhookReceiver] Lab result: {patient_id} {test_name}={result}")
        
        # Could emit LAB_RESULT_RECEIVED event here to dispatch to agents
        return True