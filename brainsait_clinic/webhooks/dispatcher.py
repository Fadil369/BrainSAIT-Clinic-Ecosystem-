"""
BRAINSAIT Webhook Dispatcher - n8n/Coolify integration with signing & retry.
Event-to-agent bridging: When agents emit events, dispatch to external systems.
"""
import logging
import json
import hmac
import hashlib
import asyncio
from typing import Dict, Any, Callable, List
from datetime import datetime, timedelta
import httpx

logger = logging.getLogger(__name__)


class WebhookDispatcher:
    """Base webhook dispatcher with signing and retry logic."""
    
    def __init__(self, webhook_secret: str = ""):
        self.webhook_secret = webhook_secret
        self.retry_attempts = 3
        self.retry_delay = 2  # seconds
    
    def sign_payload(self, payload: str) -> str:
        """Generate HMAC-SHA256 signature for webhook payload."""
        signature = hmac.new(
            self.webhook_secret.encode(),
            payload.encode(),
            hashlib.sha256
        ).hexdigest()
        return signature
    
    async def dispatch_with_retry(
        self,
        url: str,
        payload: Dict[str, Any],
        headers: Dict[str, str] = None,
    ) -> bool:
        """
        Send webhook with automatic retry on failure.
        Returns True if successful.
        """
        payload_json = json.dumps(payload)
        signature = self.sign_payload(payload_json)
        
        if headers is None:
            headers = {}
        
        headers.update({
            "Content-Type": "application/json",
            "X-Signature": signature,
            "X-Timestamp": datetime.utcnow().isoformat(),
        })
        
        for attempt in range(self.retry_attempts):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(url, content=payload_json, headers=headers)
                    
                    if response.status_code in [200, 201, 202]:
                        logger.info(f"✅ Webhook sent to {url} (attempt {attempt + 1})")
                        return True
                    else:
                        logger.warning(
                            f"⚠️ Webhook failed with status {response.status_code}: {response.text}"
                        )
            except Exception as e:
                logger.error(f"❌ Webhook error (attempt {attempt + 1}): {e}")
            
            if attempt < self.retry_attempts - 1:
                await asyncio.sleep(self.retry_delay)
        
        logger.error(f"❌ Webhook failed after {self.retry_attempts} attempts: {url}")
        return False


class N8nDispatcher(WebhookDispatcher):
    """n8n-specific webhook dispatcher."""
    
    async def dispatch_to_n8n(
        self,
        webhook_url: str,
        event_type: str,
        event_data: Dict[str, Any],
    ) -> bool:
        """
        Dispatch event to n8n workflow.
        
        Example n8n workflows:
        1. prescription.created → Generate PDF, send SMS
        2. lab_result.received → Send email to doctor
        3. appointment.scheduled → Send calendar invite
        """
        payload = {
            "event": event_type,
            "timestamp": datetime.utcnow().isoformat(),
            "data": event_data,
        }
        
        logger.info(f"🔗 Dispatching to n8n: {event_type}")
        
        return await self.dispatch_with_retry(webhook_url, payload)


class CoolifyDispatcher(WebhookDispatcher):
    """Coolify-specific webhook dispatcher for deployment/monitoring."""
    
    async def dispatch_deployment(
        self,
        coolify_api_url: str,
        coolify_api_key: str,
        deployment_data: Dict[str, Any],
    ) -> bool:
        """Notify Coolify of deployments or service changes."""
        headers = {
            "Authorization": f"Bearer {coolify_api_key}",
        }
        
        logger.info("🚀 Dispatching to Coolify")
        
        return await self.dispatch_with_retry(
            coolify_api_url,
            deployment_data,
            headers=headers
        )


class WebhookRegistry:
    """Registry of webhook endpoints for domain events."""
    
    def __init__(self):
        self.webhooks: Dict[str, List[str]] = {}
        # Event subscriptions: {event_type: [webhook_urls]}
    
    def subscribe(self, event_type: str, webhook_url: str):
        """Subscribe a webhook to an event type."""
        if event_type not in self.webhooks:
            self.webhooks[event_type] = []
        
        self.webhooks[event_type].append(webhook_url)
        logger.info(f"✅ Subscribed {webhook_url} to {event_type}")
    
    def unsubscribe(self, event_type: str, webhook_url: str):
        """Unsubscribe a webhook from an event type."""
        if event_type in self.webhooks:
            self.webhooks[event_type].remove(webhook_url)
    
    async def dispatch_event(
        self,
        event_type: str,
        event_data: Dict[str, Any],
    ) -> List[bool]:
        """Dispatch event to all subscribed webhooks."""
        if event_type not in self.webhooks:
            return []
        
        urls = self.webhooks[event_type]
        dispatcher = N8nDispatcher()
        
        results = []
        for url in urls:
            result = await dispatcher.dispatch_to_n8n(
                webhook_url=url,
                event_type=event_type,
                event_data=event_data,
            )
            results.append(result)
        
        return results


# ==================== EXAMPLE USAGE ====================

"""
# In your agent code:

from brainsait_clinic.webhooks.dispatcher import N8nDispatcher

dispatcher = N8nDispatcher(webhook_secret="your-secret")

# When DoctorLinc creates a prescription:
await dispatcher.dispatch_to_n8n(
    webhook_url="https://n8n.example.com/webhook/rx-created",
    event_type="prescription.created",
    event_data={
        "prescription_id": "rx-123",
        "patient_id": "patient-456",
        "medication": "Aspirin",
    }
)

# n8n workflow receives the event and:
# 1. Generates prescription PDF
# 2. Sends SMS to patient
# 3. Logs to ERP
# 4. Updates CRM
"""
