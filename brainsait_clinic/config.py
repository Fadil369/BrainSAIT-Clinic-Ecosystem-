"""
BrainSAIT Clinic configuration shim.

This module re-exports the root configuration objects so existing imports
(`brainsait_clinic.config`) remain valid while the codebase is being split into
an installable package.
"""
from brainsait_config import (  # noqa: F401
    ComplianceLevel,
    Environment,
    Settings,
    UserRole,
    settings,
)

__all__ = [
    "ComplianceLevel",
    "Environment",
    "Settings",
    "UserRole",
    "settings",
]
