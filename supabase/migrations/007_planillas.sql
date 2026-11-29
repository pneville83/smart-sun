-- ============================================================
-- Smart Sun · migración 007
-- Datos que el agente debe recoger antes de agendar:
--   planilla (consumo) → dirección → teléfono de contacto → visita
--
-- El orden lo lleva el código, no el modelo. Aquí solo se guarda.
-- ============================================================

alter table public.leads
    add column if not exists address text,
    add column if not exists contact_phone text,
    add column if not exists visit_requested boolean not null default false;

create table if not exists public.bills (
    id           uuid primary key default gen_random_uuid(),
    lead_id      uuid not null references public.leads(id) on delete cascade,
    -- Consumo promedio mensual leído de la planilla (kWh).
    kwh_promedio numeric(10, 2),
    periodo      text,
    medidor      text,
    -- 'gemini' | 'manual' | 'pdf'
    fuente       text not null default 'gemini',
    created_at   timestamptz not null default now()
);

create index if not exists bills_lead_idx on public.bills (lead_id, created_at desc);

alter table public.bills enable row level security;

comment on table public.bills is
'Consumo leído de la planilla del cliente. RLS cerrado: acceso solo por backend.';
