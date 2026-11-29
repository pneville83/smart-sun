-- ============================================================
-- Smart Sun · migración 005
-- Buzón de salida.
--
-- El puente solo responde hoy: no puede iniciar conversaciones. Para que el
-- agente escriba primero, el backend deja el mensaje aquí y el puente lo
-- recoge cada pocos segundos. Sin cola no hay contacto saliente.
-- ============================================================

create table if not exists public.outbox (
    id          uuid primary key default gen_random_uuid(),
    lead_id     uuid references public.leads(id) on delete cascade,
    phone       text not null,
    body        text not null,
    -- pendiente → enviando → enviado | error
    status      text not null default 'pendiente'
                check (status in ('pendiente', 'enviando', 'enviado', 'error')),
    attempts    int not null default 0,
    last_error  text,
    created_at  timestamptz not null default now(),
    sent_at     timestamptz
);

create index if not exists outbox_pendientes_idx
    on public.outbox (status, created_at);

alter table public.outbox enable row level security;

comment on table public.outbox is
'Cola de mensajes salientes. El puente la consulta; el backend la llena.';
