-- ============================================================
-- Smart Sun · migración 006
-- Envío forzado.
--
-- El agente no escribe de noche: los mensajes se quedan en cola hasta la
-- mañana. Pero José prueba cuando puede, así que una orden con "ahora" o
-- "prueba" se marca como forzada y sale sin esperar el horario.
-- ============================================================

alter table public.outbox
    add column if not exists forzar boolean not null default false;

comment on column public.outbox.forzar is
'Si es true, se envía sin respetar el horario de silencio. Solo para pruebas.';
