-- ============================================================
-- Smart Sun · migración 002
-- Keep-alive de Supabase.
--
-- Problema: los proyectos free se pausan tras un periodo de inactividad.
-- Solución: una función que ESCRIBE una fila (y limpia las viejas).
--
-- Diferencia con el patrón habitual: la tabla NO es accesible por anon.
-- anon solo puede ejecutar esta función, que no acepta parámetros,
-- así que no hay nada que inyectar ni datos que leer o borrar.
-- ============================================================

create table if not exists public.health_check (
    id          bigint generated always as identity primary key,
    checked_at  timestamptz not null default now()
);

-- RLS cerrado y sin políticas: la tabla es inalcanzable desde la API.
alter table public.health_check enable row level security;
revoke all on public.health_check from anon, authenticated;

-- ------------------------------------------------------------
-- La única puerta: una función sin argumentos que escribe.
-- security definer = corre con los permisos del dueño (postgres),
-- por eso puede escribir aunque anon no tenga acceso a la tabla.
-- ------------------------------------------------------------
create or replace function public.ping_health()
returns json
language plpgsql
security definer
set search_path = public
as $$
begin
    insert into public.health_check default values;

    -- Conserva solo las últimas 100 filas: la tabla no crece sin freno.
    delete from public.health_check
    where id <= (select coalesce(max(id), 0) - 100 from public.health_check);

    return json_build_object('ok', true, 'at', now());
end;
$$;

-- Nadie más puede ejecutarla; anon sí, porque será quien haga el ping.
revoke all on function public.ping_health() from public;
grant execute on function public.ping_health() to anon;

comment on function public.ping_health() is
'Keep-alive: escribe en health_check y limpia filas viejas. Llamar por POST /rest/v1/rpc/ping_health con la anon key.';
