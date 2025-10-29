"""
BRAINSAIT Webhook Receiver - Receive webhooks from external systems.
Validate signatures, parse events, trigger internal agents.
"""
import logging
import hmac
import hashlib
import json
from typing import Dict, Any
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class WebhookReceiver:
    """Receive and validate webhooks from external systems."""
    
    def __init__(self, webhook_secret: str = ""):
        self.webhook_secret = webhook_secret
        self.max_age_seconds = 300  # 5 minutes
    
    def verify_signature(self, payload: str, signature: str) -> bool:
        """Verify HMAC-SHA256 signature of webhook payload."""
        expected_signature = hmac.new(
            self.webhook_secret.encode(),
            payload.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_signature)
    
    def verify_timestamp(self, timestamp_str: str) -> bool:
        """Verify webhook is recent (prevent replay attacks)."""
        try:
            timestamp = datetime.fromisoformat(timestamp_str)
            age = datetime.utcnow() - timestamp
            
            if age > timedelta(seconds=self.max_age_seconds):
                logger.warning(f"⚠️ Webhook too old: {age.total_seconds()}s")
                return False
            
            return True
        except Exception as e:
            logger.error(f"❌ Timestamp verification failed: {e}")
            return False
    
    async def process_webhook(
        self,
        payload: str,
        signature: str,
        timestamp: str,
        handler_callback=None,
    ) -> Dict[str, Any]:
        """
        Process incoming webhook:
        1. Verify signature
        2. Verify timestamp (prevent replay)
        3. Parse payload
        4. Trigger handler
        """
        # Verify signature
        if not self.verify_signature(payload, signature):
            logger.error("❌ Webhook signature verification failed")
            return {
                "status": "error",
                "message": "Signature verification failed",
            }
        
        # Verify timestamp
        if not self.verify_timestamp(timestamp):
            logger.error("❌ Webhook timestamp verification failed")
            return {
                "status": "error",
                "message": "Timestamp verification failed",
            }
        
        # Parse payload
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as e:
            logger.error(f"❌ JSON parsing failed: {e}")
            return {
                "status": "error",
                "message": "Invalid JSON payload",
            }
        
        logger.info(f"✅ Webhook validated: {data.get('event', 'unknown')}")
        
        # Call handler callback
        if handler_callback:
            try:
                result = await handler_callback(data)
                return {"status": "success", "result": result}
            except Exception as e:
                logger.error(f"❌ Handler error: {e}")
                return {"status": "error", "message": str(e)}
        
        return {"status": "success", "data": data}


# ==================== EXAMPLE: Lab System Webhook ====================

"""
# Lab system sends results via webhook:

POST /webhooks/lab-result
Authorization: ...
X-Signature: hmac-sha256-hash
X-Timestamp: 2024-01-01T10:00:00Z

{
    "event": "lab.result_completed",
    "timestamp": "2024-01-01T10:00:00Z",
    "data": {
        "order_id": "lab-patient-123-1704110400",
        "test_code": "2345-7",
        "test_name": "Blood Glucose",
        "result": 220,
        "unit": "mg/dL",
        "reference_range": {"low": 70, "high": 100}
    }
}

# BrainSAIT webhook receiver validates & processes:
1. Verifies HMAC signature
2. Checks timestamp freshness
3. Creates Observation in DB
4. Triggers DoctorLinc CDS
5. Emits "lab_result.received" event
6. Returns 200 OK to lab system
"""


async def handle_lab_result(lab_data: Dict[str, Any]):
    """Example handler for lab result webhook."""
    logger.info(f"📊 Processing lab result: {lab_data.get('test_name')}")
    
    # TODO: Create observation, trigger CDS, etc.
    
    return {"processed": True}


async def handle_external_prescription(rx_data: Dict[str, Any]):
    """Example handler for external system creating prescription."""
    logger.info(f"💊 Processing external prescription")
    
    # TODO: Create prescription from external system data
    
    return {"prescription_created": True}
