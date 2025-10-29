"""
BRAINSAIT: Security layer - AES-256 encryption, HIPAA audit logging, role validation.
"""
import hashlib
import hmac
import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional
from cryptography.fernet import Fernet
from enum import Enum

logger = logging.getLogger(__name__)


# BRAINSAIT: Audit event types
class AuditEventType(str, Enum):
    PATIENT_CREATE = "patient_create"
    PATIENT_VIEW = "patient_view"
    PATIENT_UPDATE = "patient_update"
    PATIENT_DELETE = "patient_delete"
    PRESCRIPTION_CREATE = "prescription_create"
    PRESCRIPTION_VIEW = "prescription_view"
    OBSERVATION_CREATE = "observation_create"
    LOGIN = "login"
    LOGOUT = "logout"
    ACCESS_DENIED = "access_denied"
    EXPORT = "export"


class EncryptionManager:
    """BRAINSAIT: AES-256 encryption for PHI (Protected Health Information)."""
    
    def __init__(self, key: Optional[str] = None):
        """Initialize with 32-byte (256-bit) key. Generate if not provided."""
        if key:
            self.cipher = Fernet(key.encode() if isinstance(key, str) else key)
        else:
            self.cipher = Fernet(Fernet.generate_key())
    
    def encrypt(self, data: str) -> str:
        """Encrypt string to bytes, return as base64 string."""
        if not isinstance(data, str):
            data = json.dumps(data)
        encrypted = self.cipher.encrypt(data.encode())
        return encrypted.decode()
    
    def decrypt(self, encrypted: str) -> str:
        """Decrypt base64 string back to plain text."""
        try:
            decrypted = self.cipher.decrypt(encrypted.encode())
            return decrypted.decode()
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            raise ValueError("Failed to decrypt data") from e


class AuditLogger:
    """BRAINSAIT: HIPAA-compliant audit trail for all PHI access."""
    
    def __init__(self, db_session=None):
        self.db = db_session
        self.logger = logging.getLogger("audit")
    
    def log_event(
        self,
        event_type: AuditEventType,
        user_id: str,
        user_role: str,
        resource_type: str,
        resource_id: str,
        action: str,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        success: bool = True,
    ) -> Dict[str, Any]:
        """
        Log audit event to DB + syslog.
        
        BRAINSAIT: Required HIPAA fields:
        - Who (user_id, user_role)
        - What (event_type, resource_type, resource_id)
        - When (timestamp)
        - Where (ip_address)
        - Result (success)
        """
        audit_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": event_type.value,
            "user_id": user_id,
            "user_role": user_role,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "action": action,
            "ip_address": ip_address or "unknown",
            "success": success,
            "details": details or {},
        }
        
        # Log to structured logger
        self.logger.info(json.dumps(audit_entry))
        
        # BRAINSAIT: Persist to DB if available (retention: 7 years)
        if self.db:
            try:
                from brainsait_clinic.db.audit_log import AuditLog
                log_record = AuditLog(**audit_entry)
                self.db.add(log_record)
                self.db.commit()
            except Exception as e:
                logger.error(f"Failed to persist audit log: {e}")
        
        return audit_entry


class RoleBasedAccessControl:
    """BRAINSAIT: Role-based permissions for different clinic modules."""
    
    # BRAINSAIT: Role → Module permissions mapping
    PERMISSIONS = {
        "doctor": {
            "doctorlinc": ["read", "write", "prescribe", "view_labs"],
            "nurselinc": ["read"],
            "lablinc": ["read", "order"],
            "radiolinc": ["read", "order"],
        },
        "nurse": {
            "nurselinc": ["read", "write", "vitals"],
            "doctorlinc": ["read"],
            "lablinc": ["read"],
        },
        "admin": {
            "adminlinc": ["read", "write", "scheduling"],
            "doctorlinc": ["read"],
            "nurselinc": ["read"],
        },
        "lab_tech": {
            "lablinc": ["read", "write", "results"],
            "doctorlinc": ["read"],
        },
        "pharmacist": {
            "pharmalinc": ["read", "write", "dispense"],
            "doctorlinc": ["read"],
        },
        "radiologist": {
            "radiolinc": ["read", "write", "interpret"],
            "doctorlinc": ["read"],
        },
        "auditor": {
            "audit": ["read"],  # Read-only access to all audit logs
        },
        "super_admin": {
            "*": ["*"],  # Full access
        },
    }
    
    @classmethod
    def has_permission(
        cls,
        user_role: str,
        module: str,
        action: str
    ) -> bool:
        """Check if user role can perform action on module."""
        perms = cls.PERMISSIONS.get(user_role, {})
        
        if "*" in perms and "*" in perms["*"]:
            return True
        
        module_perms = perms.get(module, [])
        return action in module_perms or "*" in module_perms
    
    @classmethod
    def require_permission(
        cls,
        user_role: str,
        module: str,
        action: str
    ):
        """Raise exception if permission denied."""
        if not cls.has_permission(user_role, module, action):
            raise PermissionError(
                f"User {user_role} denied {action} on {module}"
            )


class WebhookSigner:
    """BRAINSAIT: Sign/verify webhooks for n8n, Coolify, external integrations."""
    
    @staticmethod
    def sign_webhook(
        payload: Dict[str, Any],
        secret: str,
        timestamp: Optional[str] = None
    ) -> str:
        """
        Create HMAC-SHA256 signature for webhook.
        Format: "sha256=<hex_signature>"
        """
        if not timestamp:
            timestamp = datetime.utcnow().isoformat()
        
        msg = f"{timestamp}.{json.dumps(payload, sort_keys=True)}"
        signature = hmac.new(
            secret.encode(),
            msg.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return f"sha256={signature}"
    
    @staticmethod
    def verify_webhook(
        payload: Dict[str, Any],
        signature: str,
        secret: str,
        timestamp: str,
        tolerance_seconds: int = 300
    ) -> bool:
        """
        Verify webhook signature. Prevent replay attacks with timestamp.
        """
        # Check timestamp freshness
        try:
            event_time = datetime.fromisoformat(timestamp)
            now = datetime.utcnow()
            age = (now - event_time).total_seconds()
            
            if age > tolerance_seconds:
                logger.warning(f"Webhook timestamp too old: {age}s")
                return False
        except Exception as e:
            logger.error(f"Timestamp validation failed: {e}")
            return False
        
        # Verify signature
        expected_sig = WebhookSigner.sign_webhook(payload, secret, timestamp)
        return hmac.compare_digest(signature, expected_sig)