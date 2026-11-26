-- ============================================================
-- Smart Sun · migración 003
-- Permisos de tabla para el backend.
--
-- RLS y GRANT son capas distintas:
--   RLS   → qué FILAS puedes ver
--   GRANT → si puedes tocar la TABLA
-- El backend usa service_role, que se salta RLS, pero igual necesita
-- permiso sobre la tabla. Sin esto: "permission denied for table leads".
--
-- Orden de ejecución en un proyecto nuevo: 001 → 002 → 003.
-- ============================================================

grant usage on schema public to service_role;

-- Tablas y secuencias que ya existen
grant all privileges on all tables in schema public to service_role;
grant all privileges on all sequences in schema public to service_role;

-- Y las que se creen en el futuro (mensajes, planillas, cotizaciones...)
alter default privileges in schema public
    grant all on tables to service_role;
alter default privileges in schema public
    grant all on sequences to service_role;

-- Nota: anon y authenticated NO reciben permisos de tabla a propósito.
-- El panel habla con el backend, no con Supabase. Si alguien usa la anon key
-- directamente contra la API, encontrará "permission denied" antes de que RLS
-- siquiera opine. Es una capa más, no un descuido.
