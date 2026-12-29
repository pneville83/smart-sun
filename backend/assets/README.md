# Activos de marca para el Creativo

El agente Creativo compone las piezas gráficas con estos archivos:

- `brand/logo.png` — logo de SunSmart en PNG con fondo transparente.
- `photos/*.jpg|jpeg|png|webp` — fotos reales de instalaciones, equipos y sitio.
- `fonts/DejaVuSans*.ttf` — tipografías incluidas (licencia libre).

Si falta `logo.png`, el Creativo usa un logo provisional de texto.
Si no hay fotos, usa un fondo verde de marca. Cuando se agreguen los archivos
reales, basta con volver a pulsar **Generar imágenes (Creativo)** en el panel.

Las imágenes generadas se guardan en `backend/media/creative/` y no se versionan.
