"""BRAINSAIT FastAPI - Lab Order endpoints"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from brainsait_clinic.db.models import LabOrderModel, PatientModel

router = APIRouter(prefix="/lab-orders", tags=["lab-orders"])


@router.get("/", response_model=list)
async def list_lab_orders(
    patient_id: str = None,
    status: str = None,
    session: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
):
    """List lab orders."""
    query = session.query(LabOrderModel).filter_by(is_deleted=False)
    
    if patient_id:
        query = query.filter_by(patient_id=patient_id)
    if status:
        query = query.filter_by(status=status)
    
    orders = query.order_by(
        LabOrderModel.ordered_at.desc()
    ).offset(skip).limit(limit).all()
    
    return [
        {
            "id": order.id,
            "patient_id": order.patient_id,
            "test_names": order.test_names,
            "status": order.status,
            "ordered_at": order.ordered_at.isoformat() if order.ordered_at else None,
        }
        for order in orders
    ]


@router.get("/{order_id}")
async def get_lab_order(
    order_id: str,
    session: Session = Depends(get_db),
):
    """Get lab order details."""
    order = session.query(LabOrderModel).filter_by(
        id=order_id,
        is_deleted=False
    ).first()
    
    if not order:
        raise HTTPException(status_code=404, detail="Lab order not found")
    
    return {
        "id": order.id,
        "patient_id": order.patient_id,
        "test_codes": order.test_codes,
        "test_names": order.test_names,
        "status": order.status,
        "results": order.results,
        "barcode": order.barcode,
    }


@router.post("/", status_code=201)
async def create_lab_order(
    patient_id: str,
    test_codes: List[str],
    test_names: List[str],
    priority: str = "routine",
    notes: str = None,
    session: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
    doctor_agent = Depends(get_doctor_linc),
):
    """Create lab order (doctor only)."""
    # Verify patient exists
    patient = session.query(PatientModel).filter_by(
        id=patient_id,
        is_deleted=False
    ).first()
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    # Use DoctorLinc agent
    lab_order = doctor_agent.order_lab_test(
        session=session,
        patient_id=patient_id,
        test_codes=test_codes,
        test_names=test_names,
        priority=priority,
        notes=notes,
        user_id=user_id,
    )
    
    return {
        "id": lab_order.id,
        "patient_id": lab_order.patient_id,
        "test_codes": lab_order.test_codes,
        "test_names": lab_order.test_names,
        "status": lab_order.status,
    }


# ==================== DEPENDENCIES ====================

def get_db():
    pass


def get_user_id() -> str:
    return "user-123"


def get_doctor_linc():
    # TODO: Inject DoctorLinc agent
    pass
