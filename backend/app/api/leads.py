"""Interesados. Todo lo que hay aquí exige sesión iniciada."""

from fastapi import APIRouter, Depends, HTTPException, status
from supabase import Client

from app.api.deps import require_session
from app.db import get_db

# La dependencia va en el router: cualquier ruta que se agregue aquí
# nace protegida. Es más difícil olvidarse que ponerla ruta por ruta.
router = APIRouter(prefix="/api", tags=["leads"], dependencies=[Depends(require_session)])

COLUMNAS = "id,full_name,phone,email,status,source,created_at"


@router.get("/leads")
def listar_leads(db: Client | None = Depends(get_db)) -> dict:
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Base de datos no configurada",
        )
    respuesta = (
        db.table("leads")
        .select(COLUMNAS)
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    )
    return {"items": respuesta.data}
