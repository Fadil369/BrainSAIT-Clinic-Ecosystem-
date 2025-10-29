"""BRAINSAIT FastAPI Routes - CRUD endpoints for healthcare domain"""
from brainsait_clinic.api.routes.patients import router as patients_router
from brainsait_clinic.api.routes.prescriptions import router as prescriptions_router
from brainsait_clinic.api.routes.observations import router as observations_router
from brainsait_clinic.api.routes.lab_orders import router as lab_orders_router

__all__ = [
    "patients_router",
    "prescriptions_router",
    "observations_router",
    "lab_orders_router",
]
