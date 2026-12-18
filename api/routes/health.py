from api.database import get_db
from api.schemas import HealthOut
from sqlalchemy import text
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends

router = APIRouter()


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return HealthOut(status="ok", database="ok")
    except Exception:
        return HealthOut(status="degraded", database="unreachable")
