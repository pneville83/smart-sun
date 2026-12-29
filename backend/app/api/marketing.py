"""Marketing: cuentas (switch) y borradores del Director."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from supabase import Client

from app.api.deps import require_session
from app.db import get_db
from app.services.marketing import (
    PLATAFORMAS,
    avisar_a_jose,
    sembrar_borradores,
)

router = APIRouter(
    prefix="/api/marketing",
    tags=["marketing"],
    dependencies=[Depends(require_session)],
)


class CuentaEntrante(BaseModel):
    platform: str
    handle: str | None = None
    account_id: str | None = None
    status: str = "pendiente"
    notes: str | None = None


class CuentaCambios(BaseModel):
    handle: str | None = None
    account_id: str | None = None
    status: str | None = None
    notes: str | None = None
    token_ref: str | None = None


class EstadoPost(BaseModel):
    status: str


def _db(db: Client | None) -> Client:
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Base de datos no configurada",
        )
    return db


@router.get("/accounts")
def listar_cuentas(db: Client | None = Depends(get_db)) -> dict:
    base = _db(db)
    r = base.table("social_accounts").select("*").order("platform").execute()
    return {"items": r.data or []}


@router.post("/accounts")
def crear_cuenta(datos: CuentaEntrante, db: Client | None = Depends(get_db)) -> dict:
    base = _db(db)
    if datos.platform not in PLATAFORMAS:
        raise HTTPException(400, f"Plataforma no válida. Use: {', '.join(PLATAFORMAS)}")
    if datos.status not in ("pendiente", "activo", "pausa"):
        raise HTTPException(400, "Estado no válido")

    existente = (
        base.table("social_accounts")
        .select("id")
        .eq("platform", datos.platform)
        .limit(1)
        .execute()
    )
    if existente.data:
        raise HTTPException(
            409,
            "Ya existe una cuenta para esa plataforma. Use PATCH para actualizarla.",
        )

    r = (
        base.table("social_accounts")
        .insert(datos.model_dump(exclude_none=True))
        .execute()
    )
    return {"item": (r.data or [None])[0]}


@router.patch("/accounts/{cuenta_id}")
def actualizar_cuenta(
    cuenta_id: str,
    cambios: CuentaCambios,
    db: Client | None = Depends(get_db),
) -> dict:
    base = _db(db)
    datos = cambios.model_dump(exclude_none=True)
    if not datos:
        raise HTTPException(400, "No hay cambios")
    if "status" in datos and datos["status"] not in ("pendiente", "activo", "pausa"):
        raise HTTPException(400, "Estado no válido")

    r = (
        base.table("social_accounts")
        .update(datos)
        .eq("id", cuenta_id)
        .execute()
    )
    return {"item": (r.data or [None])[0]}


@router.get("/posts")
def listar_posts(
    estado: str | None = Query(default=None),
    db: Client | None = Depends(get_db),
) -> dict:
    base = _db(db)
    consulta = base.table("marketing_posts").select("*").order("scheduled_at")
    if estado:
        consulta = consulta.eq("status", estado)
    r = consulta.limit(100).execute()
    return {"items": r.data or []}


@router.post("/posts/seed")
def sembrar(db: Client | None = Depends(get_db)) -> dict:
    return sembrar_borradores(_db(db))


@router.post("/run")
def ejecutar_director(db: Client | None = Depends(get_db)) -> dict:
    """El Director genera los borradores y deja el resumen para José."""
    base = _db(db)
    resultado = sembrar_borradores(base)
    avisado = avisar_a_jose(base)
    return {**resultado, "avisado_a_jose": avisado}


@router.patch("/posts/{post_id}")
def cambiar_estado_post(
    post_id: str,
    cambios: EstadoPost,
    db: Client | None = Depends(get_db),
) -> dict:
    base = _db(db)
    if cambios.status not in ("aprobado", "rechazado", "pendiente_aprobacion"):
        raise HTTPException(
            400,
            "Estado no válido para aprobación (aprobado, rechazado, pendiente_aprobacion)",
        )
    r = (
        base.table("marketing_posts")
        .update({"status": cambios.status})
        .eq("id", post_id)
        .execute()
    )
    return {"item": (r.data or [None])[0]}
