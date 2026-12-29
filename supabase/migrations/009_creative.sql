-- ============================================================
-- SunSmart · migración 009
-- Creativo: titular e imagen generada por post.
-- ============================================================

alter table public.marketing_posts
    add column if not exists headline text,
    add column if not exists media_path text;

comment on column public.marketing_posts.headline is
'Titular corto que usa el Creativo para la pieza gráfica.';
comment on column public.marketing_posts.media_path is
'Ruta relativa de la imagen generada (ej. creative/<id>.jpg).';
