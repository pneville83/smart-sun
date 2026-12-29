-- ============================================================
-- SunSmart · migración 008
-- Marketing: cuentas de redes (switch) y borradores de contenido.
--
-- El Director lee `social_accounts` para saber dónde publicar. Si José cambia
-- de página o de red, se actualiza la fila y se reconecta el token: el código
-- no se toca. Los borradores de `marketing_posts` se aprueban antes de salir.
-- ============================================================

create table if not exists public.social_accounts (
    id          uuid primary key default gen_random_uuid(),
    -- facebook | instagram | x | tiktok
    platform    text not null,
    handle      text,
    account_id  text,
    -- pendiente | activo | pausa
    status      text not null default 'pendiente'
                check (status in ('pendiente', 'activo', 'pausa')),
    -- Nombre de la variable/ secreto donde vive el token. Nunca el token aquí.
    token_ref   text,
    notes       text,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now(),
    unique (platform)
);

create table if not exists public.marketing_posts (
    id           uuid primary key default gen_random_uuid(),
    platform     text not null check (platform in ('facebook', 'instagram', 'x', 'tiktok')),
    content      text not null,
    media_hint   text,
    -- Fecha/hora deseada de publicación, en hora de Ecuador.
    scheduled_at timestamptz,
    -- pendiente_aprobacion | aprobado | rechazado | publicado | error
    status       text not null default 'pendiente_aprobacion',
    content_key  text unique,
    external_id  text,
    error        text,
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now()
);

create index if not exists marketing_posts_status_idx
    on public.marketing_posts (status, scheduled_at);

alter table public.social_accounts enable row level security;
alter table public.marketing_posts enable row level security;

comment on table public.social_accounts is
'Switch de redes: cambiar de página/cuenta es actualizar esta fila y reconectar el token.';
comment on table public.marketing_posts is
'Borradores y publicaciones del equipo de marketing. Aprobación antes de publicar.';
