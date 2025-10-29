"""
BRAINSAIT: Configuration & environment loading with HIPAA compliance.
"""
import os
from enum import Enum
from pydantic_settings import BaseSettings
from typing import Optional


class Environment(str, Enum):
    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


class Settings(BaseSettings):
    """BRAINSAIT: Load config from .env with validation."""
    
    # Environment & deployment
    ENVIRONMENT: Environment = Environment.DEV
    DEBUG: bool = True
    
    # Database (PostgreSQL for HIPAA audit compliance)
    DATABASE_URL: str = "sqlite:///brainsait_clinic.db"
    DB_ECHO: bool = False
    
    # Redis (for event bus, caching, distributed agents)
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_WORKERS: int = 4
    
    # Security & HIPAA
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-change-in-prod")
    ENCRYPTION_KEY: str = os.getenv("ENCRYPTION_KEY", "")  # 32 bytes for AES-256
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    AUDIT_LOG_RETENTION_DAYS: int = 2555  # 7 years per HIPAA
    
    # NPHIES (Saudi health interop)
    NPHIES_ENABLED: bool = True
    NPHIES_API_URL: str = "https://nphies.salic.org.sa/api"
    NPHIES_API_KEY: str = os.getenv("NPHIES_API_KEY", "")
    
    # Webhooks & external integrations
    WEBHOOK_SECRET: str = os.getenv("WEBHOOK_SECRET", "webhook-secret")
    N8N_WEBHOOK_URL: Optional[str] = os.getenv("N8N_WEBHOOK_URL")
    COOLIFY_API_KEY: Optional[str] = os.getenv("COOLIFY_API_KEY")
    
    # LLM / AI agents (OpenAI, Anthropic)
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    
    # Observability
    SENTRY_DSN: Optional[str] = os.getenv("SENTRY_DSN")
    LOG_LEVEL: str = "INFO"
    
    # UI
    UI_THEME: str = "brainsait"  # Custom Tkinter theme
    ENABLE_RTL: bool = True  # Arabic/bilingual support
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()


# BRAINSAIT: Role-based access control (RBAC)
class UserRole(str, Enum):
    DOCTOR = "doctor"
    NURSE = "nurse"
    ADMIN = "admin"
    LAB_TECH = "lab_tech"
    PHARMACIST = "pharmacist"
    RADIOLOGIST = "radiologist"
    AUDITOR = "auditor"  # HIPAA compliance
    SUPER_ADMIN = "super_admin"


# BRAINSAIT: Compliance levels
class ComplianceLevel(str, Enum):
    HIPAA = "hipaa"           # US healthcare
    NPHIES = "nphies"         # Saudi Arabia
    GDPR = "gdpr"             # Europe
    HYBRID = "hybrid"         # Multi-region