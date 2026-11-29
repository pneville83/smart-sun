# Smart Sun · Agente comercial

Asistente de ventas para **Smart Sun**, la empresa de instalación fotovoltaica de José.
Consigue interesados, les pide la planilla de luz, la lee, y agenda la visita técnica.

> **Estado:** Fase 1, pasos 1–3 completados — backend en Render, panel en Vercel con login,
> y puente de WhatsApp respondiendo de punta a punta. Siguiente: paso 4, el agente que conversa.
>
> Los documentos de trabajo (entrevista, alcance, arquitectura, diagramas) **no viven en este repo**:
> contienen información del cliente y estrategia comercial. Se excluyen por `.gitignore`.

## Estructura

```
smart_sun/
├── .env.example              plantilla de variables (copiar a .env)
├── .gitignore / .dockerignore
├── docker-compose.yml        backend en local
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── main.py           arranque, CORS, cabeceras de seguridad
│   │   ├── config.py         variables de entorno tipadas
│   │   ├── db.py             cliente de Supabase
│   │   ├── core/
│   │   │   └── security.py   contraseña (PBKDF2) y token de sesión
│   │   └── api/
│   │       ├── health.py     GET /health
│   │       ├── auth.py       login, logout, /me
│   │       ├── leads.py      GET /api/leads (protegido)
│   │       └── webhooks.py   POST /api/webhooks/whatsapp (firmado)
│   └── tests/
├── bridge/
│   ├── README.md
│   ├── package.json
│   └── src/
│       └── index.js          Baileys → backend → WhatsApp
└── supabase/
    └── migrations/
        ├── 001_init.sql        leads + visits, con RLS cerrado
        ├── 002_health_check.sql keep-alive de Supabase
        └── 003_grants.sql      permisos para service_role
```

**Solo en local, fuera del repo** (los excluye `.gitignore`):
`CONTEXTO_PROYECTO_2.md`, `ALCANCE_V1.md`, `ARQUITECTURA.md`, `PREGUNTAS_0.2.md`,
`RESUMEN_0.1.md` y `docs/` (diagramas).

**Todavía no existen** (llegan en su paso, no antes):
`frontend/` (paso 2), `bridge/` (paso 3), `app/services/` y `app/models/` (paso 3+),
`backend/app/api/webhooks.py` (paso 3).

## Levantarlo en local

**Git Bash** (MINGW64). Ojo: en bash la barra es `/`, no `\` — con `\` el comando se rompe.

```bash
# 1. Variables de entorno
cp .env.example .env

# 2. Entorno de Python
cd backend
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements-dev.txt

# 3. Pruebas (no necesitan Supabase: usan un cliente falso)
pytest

# 4. Servidor
uvicorn app.main:app --reload
```

**PowerShell**

```powershell
copy .env.example .env
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest
uvicorn app.main:app --reload
```

Si la activación falla, no la necesites: usa la ruta directa al Python del entorno.

```bash
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest
```

Abre `http://localhost:8000/health`. Debe responder `200` con `{"status": "ok", ...}`.
Sin credenciales de Supabase responde `503` con `"db": "sin configurar"` — eso es correcto,
no un fallo del código.

## Despliegue

Es un monorepo: backend y frontend viven en la misma carpeta madre. Los dos servicios
necesitan que se les diga **dónde está su código**.

| Servicio | Plataforma | Root Directory | Notas |
|---|---|---|---|
| Backend | Render | `backend` | Runtime Docker. Health check: `/health` |
| Frontend | Vercel | `frontend` | Framework Vite. Salida: `dist` |

Si Vercel dice "No framework detected" o el build sale vacío, es que el **Root Directory**
quedó en la raíz del repo en vez de `frontend`. Se corrige en *Settings → General → Root Directory*
y hay que hacer *Redeploy* después.

El `frontend/vercel.json` reescribe `/api/*` y `/health` hacia el backend en Render, para que
el navegador vea un solo origen. Si cambia la URL del backend, se actualiza ahí.

## Seguridad (no negociable)

1. `.env` nunca se sube. Si una clave se filtra, se rota **antes** de cualquier otra cosa.
2. La `SUPABASE_SERVICE_KEY` vive solo en el backend. El frontend jamás la ve.
3. RLS activo en todas las tablas, sin políticas públicas: el backend usa la service key.
4. Los logs no llevan teléfonos, direcciones ni consumos.
5. Nada que parezca una factura mientras no exista facturación legal.

## Cómo trabajamos

- Un paso a la vez, con checkoff: no se empieza el siguiente hasta que el anterior funciona.
- Cada paso se pone en marcha solo. Si el paso 5 falla, el 4 sigue vendiendo.
- El código lo escribe el dueño del proyecto; la revisión es del tutor.
