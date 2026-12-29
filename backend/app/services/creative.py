"""El Creativo: compone la pieza gráfica de cada borrador.

Usa plantillas deterministas (no imagen generativa por IA) para que el logo y
los textos salgan siempre correctos. Toma:
- logo de `assets/brand/logo.png` (si no existe, dibuja un logo simple)
- fotos de `assets/photos/*.jpg|png`
- titular del post
- los colores de SunSmart (verde y amarillo)

Exporta JPG por formato: cuadrado (IG), horizontal (FB/X) y vertical (TikTok).
"""

from __future__ import annotations

from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:  # pragma: no cover
    Image = None

from app.services.marketing import HEADLINES

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/
ASSETS_DIR = BASE_DIR / "assets"
FONT_DIR = ASSETS_DIR / "fonts"
BRAND_DIR = ASSETS_DIR / "brand"
PHOTOS_DIR = ASSETS_DIR / "photos"
MEDIA_DIR = BASE_DIR / "media"
CREATIVE_DIR = MEDIA_DIR / "creative"

VERDE = (11, 93, 42)
VERDE_OSCURO = (8, 55, 27)
AMARILLO = (247, 210, 31)
BLANCO = (255, 255, 255)

TAMANOS = {
    "facebook": (1200, 630),
    "instagram": (1080, 1080),
    "x": (1600, 900),
    "tiktok": (1080, 1920),
}


def _fuente(tamano: int, negrita: bool = False):
    nombre = "DejaVuSans-Bold.ttf" if negrita else "DejaVuSans.ttf"
    ruta = FONT_DIR / nombre
    if ruta.exists():
        return ImageFont.truetype(str(ruta), tamano)
    return ImageFont.truetype(nombre, tamano)


def _envolver(draw, texto: str, fuente, ancho_max: int) -> list[str]:
    palabras = texto.split()
    lineas: list[str] = []
    actual = ""
    for palabra in palabras:
        prueba = (actual + " " + palabra).strip()
        if draw.textlength(prueba, font=fuente) <= ancho_max or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def _elegir_foto(post: dict) -> Path | None:
    if not PHOTOS_DIR.exists():
        return None
    fotos = sorted(
        p
        for p in PHOTOS_DIR.iterdir()
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
    )
    if not fotos:
        return None
    clave = post.get("content_key") or post.get("id") or ""
    indice = sum(ord(c) for c in clave) % len(fotos)
    return fotos[indice]


def _titular(post: dict) -> str:
    if post.get("headline"):
        return post["headline"]
    clave = post.get("content_key") or ""
    for idea_clave, titular in HEADLINES.items():
        if clave.startswith(idea_clave):
            return titular
    return "Energía solar que trabaja para ti"


def _fondo_marca(w: int, h: int):
    """Fondo verde con una franja diagonal si no hay foto."""
    img = Image.new("RGB", (w, h), VERDE)
    draw = ImageDraw.Draw(img)
    draw.polygon(
        [(int(w * 0.55), 0), (w, 0), (w, int(h * 0.45)), (int(w * 0.75), int(h * 0.55))],
        fill=(14, 110, 50),
    )
    draw.ellipse(
        (int(w * 0.78), int(h * 0.08), int(w * 0.98), int(h * 0.30)),
        fill=(247, 210, 31),
    )
    return img


def _pegar_logo(img, max_w: int, max_h: int, x: int, y: int) -> None:
    logo_path = BRAND_DIR / "logo.png"
    if logo_path.exists():
        logo = Image.open(logo_path).convert("RGBA")
        logo.thumbnail((max_w, max_h), Image.LANCZOS)
        img.paste(logo, (x, y), logo)
        return

    # Sin logo: marca de texto sencilla con un sol.
    draw = ImageDraw.Draw(img)
    radio = max(14, max_h // 3)
    draw.ellipse((x, y, x + 2 * radio, y + 2 * radio), fill=AMARILLO)
    fuente = _fuente(max(22, int(max_h * 0.62)), True)
    draw.text((x + 2 * radio + 12, y), "SunSmart", font=fuente, fill=BLANCO)


def _dibujar_titular(draw, texto: str, x: int, y: int, ancho: int, alto: int, base: int) -> None:
    for tamano in range(base, 26, -4):
        fuente = _fuente(tamano, True)
        lineas = _envolver(draw, texto, fuente, ancho)
        alto_texto = len(lineas) * int(tamano * 1.18)
        if len(lineas) <= 3 and alto_texto <= alto:
            for i, linea in enumerate(lineas):
                draw.text((x, y + i * int(tamano * 1.18)), linea, font=fuente, fill=BLANCO)
            return
    # Si no cabe, escribe lo que sea en el tamaño mínimo.
    fuente = _fuente(26, True)
    for i, linea in enumerate(_envolver(draw, texto, fuente, ancho)[:4]):
        draw.text((x, y + i * 31), linea, font=fuente, fill=BLANCO)


def generar_imagen(post: dict) -> str:
    """Genera la pieza y devuelve la ruta relativa dentro de media/."""
    if Image is None:
        raise RuntimeError("Pillow no está instalado")

    plataforma = post.get("platform") or "instagram"
    w, h = TAMANOS.get(plataforma, (1080, 1080))
    margen = max(24, int(w * 0.055))

    foto = _elegir_foto(post)
    if foto:
        fondo = ImageOps.fit(
            Image.open(foto).convert("RGB"), (w, h), method=Image.LANCZOS
        )
    else:
        fondo = _fondo_marca(w, h)

    # Banda inferior verde translúcida para que el texto se lea siempre.
    banda_inicio = int(h * 0.50)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.rectangle((0, banda_inicio, w, h), fill=(6, 45, 25, 205))
    img = Image.alpha_composite(fondo.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    _pegar_logo(img, int(w * 0.22), int(h * 0.08), margen, margen)

    cta_h = max(48, int(h * 0.065))
    cta_y = h - margen - cta_h
    titular_y = banda_inicio + int(h * 0.035)
    titular_alto = cta_y - titular_y - int(h * 0.02)

    _dibujar_titular(
        draw,
        _titular(post),
        margen,
        titular_y,
        w - 2 * margen,
        titular_alto,
        base=max(36, int(h * 0.075)),
    )

    # CTA amarillo
    texto_cta = "Solicita tu visita técnica"
    fuente_cta = _fuente(max(18, int(cta_h * 0.42)), True)
    ancho_cta = int(draw.textlength(texto_cta, font=fuente_cta)) + int(w * 0.06)
    draw.rounded_rectangle(
        (margen, cta_y, margen + ancho_cta, cta_y + cta_h),
        radius=cta_h // 2,
        fill=AMARILLO,
    )
    draw.text(
        (margen + int(w * 0.03), cta_y + int(cta_h * 0.20)),
        texto_cta,
        font=fuente_cta,
        fill=VERDE_OSCURO,
    )

    CREATIVE_DIR.mkdir(parents=True, exist_ok=True)
    salida = CREATIVE_DIR / f"{post['id']}.jpg"
    img.save(salida, "JPEG", quality=90, optimize=True)
    return f"creative/{post['id']}.jpg"


def generar_para_post(db, post: dict) -> str:
    ruta = generar_imagen(post)
    db.table("marketing_posts").update({"media_path": ruta}).eq("id", post["id"]).execute()
    return ruta
