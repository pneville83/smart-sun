-- ============================================================
-- Smart Sun · migración 004
-- Conversaciones: cada mensaje que entra o sale queda guardado.
--
-- Sin esto no hay memoria, ni depuración, ni métricas. El agente
-- puede reescribirse; la conversación no se recupera.
-- ============================================================

-- Un teléfono, un interesado. Evita duplicados cuando el mismo
-- cliente vuelve a escribir meses después.
create unique index if not exists leads_phone_uidx
    on public.leads (phone)
    where phone is not null;

create table if not exists public.messages (
    id          uuid primary key default gen_random_uuid(),
    lead_id     uuid not null references public.leads(id) on delete cascade,
    -- 'in' = del cliente, 'out' = del agente
    direction   text not null check (direction in ('in', 'out')),
    channel     text not null default 'whatsapp',
    body        text not null,
    -- id del mensaje en WhatsApp: sirve para no guardar dos veces
    -- el mismo si el puente reintenta.
    external_id text,
    created_at  timestamptz not null default now()
);

create index if not exists messages_lead_idx
    on public.messages (lead_id, created_at);

create unique index if not exists messages_external_uidx
    on public.messages (external_id)
    where external_id is not null;

alter table public.messages enable row level security;

comment on table public.messages is
'Conversación completa. RLS cerrado: acceso solo por backend.';
