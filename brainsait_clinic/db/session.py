"""
BRAINSAIT Database: Session management and initialization.
"""
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from brainsait_clinic.config import settings
from brainsait_clinic.db.base import Base
from brainsait_clinic.db.models import (
    PatientModel,
    PrescriptionModel,
    ObservationModel,
    LabOrderModel,
    AuditLog,
)

# Create engine
engine = create_engine(
    settings.DATABASE_URL,
    echo=settings.DB_ECHO,
    pool_pre_ping=True,  # Test connections before using
    pool_size=10,
    max_overflow=20,
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """
    Initialize database: Create all tables.
    
    BRAINSAIT: Run this once on deployment or use Alembic migrations.
    """
    Base.metadata.create_all(bind=engine)


def drop_db():
    """
    Drop all tables. USE WITH CAUTION - FOR TESTING ONLY.
    """
    Base.metadata.drop_all(bind=engine)


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """
    Context manager for database sessions.
    
    Usage:
        with get_db_session() as session:
            patient = session.query(PatientModel).first()
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    """
    Dependency for FastAPI routes.
    
    Usage:
        @app.get("/patients")
        def list_patients(db: Session = Depends(get_db)):
            return db.query(PatientModel).all()
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
