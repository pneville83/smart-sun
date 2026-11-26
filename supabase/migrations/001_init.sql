-- ============================================================
-- Smart Sun · migración 001
-- Solo lo que la Fase 1 necesita en sus primeros pasos.
-- Lo demás (mensajes, planillas, estimaciones) llega en sus propios pasos.
-- ============================================================

create extension if not exists "pgcrypto";

-- ------------------------------------------------------------
-- Contactos / interesados
-- ------------------------------------------------------------
create table if not exists public.leads (
    id          uuid primary key default gen_random_uuid(),
    phone       text,
    email       text,
    full_name   text,
    -- whatsapp | correo | referido | otro
    source      text not null default 'otro',
    -- nuevo | contactado | visita_agendada | visita_hecha | cotizado | ganado | perdido
    status      text not null default 'nuevo',
    notes       text,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now(),
    constraint leads_contacto_chk check (phone is not null or email is not null)
);

create index if not exists leads_status_idx on public.leads (status);
create index if not exists leads_created_at_idx on public.leads (created_at desc);

-- ------------------------------------------------------------
-- Visitas técnicas
-- ------------------------------------------------------------
create table if not exists public.visits (
    id              uuid primary key default gen_random_uuid(),
    lead_id         uuid not null references public.leads(id) on delete cascade,
    scheduled_at    timestamptz not null,
    -- pendiente | confirmada | realizada | cancelada
    status          text not null default 'pendiente',
    google_event_id text,
    notes           text,
    created_at      timestamptz not null default now(),
    updated_at      timestamptz not null default now()
);

create index if not exists visits_scheduled_idx on public.visits (scheduled_at);
create index if not exists visits_lead_idx on public.visits (lead_id);

-- ------------------------------------------------------------
-- Seguridad: RLS cerrado por defecto
-- Sin políticas = ni la anon key ni nadie sin service role puede leer.
-- El backend usa la service key (bypassa RLS a propósito).
-- El panel NUNCA habla con Supabase directo: pasa por el backend.
-- ------------------------------------------------------------
alter table public.leads  enable row level security;
alter table public.visits enable row level security;

comment on table public.leads  is 'Interesados. RLS cerrado: acceso solo por backend.';
comment on table public.visits is 'Visitas técnicas. RLS cerrado: acceso solo por backend.';

-- ------------------------------------------------------------
-- updated_at automático
-- ------------------------------------------------------------
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists leads_set_updated_at on public.leads;
create trigger leads_set_updated_at
    before update on public.leads
    for each row execute function public.set_updated_at();

drop trigger if exists visits_set_updated_at on public.visits;
create trigger visits_set_updated_at
    before update on public.visits
    for each row execute function public.set_updated_at();
