"""
BRAINSAIT Database: SQLAlchemy base + audit mixin for HIPAA compliance.
All models inherit from Base and optionally AuditMixin for automatic timestamps.
"""
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import Column, String, DateTime, Boolean, UUID, func
from datetime import datetime
import uuid

Base = declarative_base()


class AuditMixin:
    """
    BRAINSAIT: Auto-audit timestamps + user tracking (soft deletes).
    
    Every model using this mixin automatically tracks:
    - created_by: User who created the record
    - created_at: When record was created
    - updated_by: User who last modified the record
    - updated_at: When record was last modified
    - is_deleted: Soft delete flag (for HIPAA 7-year retention)
    """
    
    created_by = Column(String, nullable=True)
    created_at = Column(
        DateTime,
        server_default=func.now(),
        default=datetime.utcnow,
        nullable=False
    )
    updated_by = Column(String, nullable=True)
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        default=datetime.utcnow,
        nullable=False
    )
    is_deleted = Column(Boolean, default=False, index=True)


def generate_uuid() -> str:
    """Generate a UUID string for primary keys."""
    return str(uuid.uuid4())
