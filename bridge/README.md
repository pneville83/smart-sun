# Puente de WhatsApp

Proceso Node que conecta el número de Smart Sun con el backend. Corre en el TV Box
(o en tu PC, para probar). No piensa: solo transporta mensajes.

## Instalación

```bash
cd bridge
npm install
cp .env.example .env      # y rellena BACKEND_URL y WEBHOOK_SECRET
```

`WEBHOOK_SECRET` debe ser **exactamente** el mismo que tiene el backend en Render.
Si no coincide, el backend responde `401` y el puente no envía nada.

## Primera conexión

```bash
npm start
```

Aparece un QR en la terminal. En el teléfono del **número nuevo**:

WhatsApp → Ajustes → Dispositivos vinculados → Vincular un dispositivo → escanear.

Cuando termine verás `Conectado a WhatsApp`. La sesión queda en `auth/` y no hace
falta volver a escanear en los siguientes arranques.

## Probar

Desde **otro** teléfono, escribe "hola" al número nuevo. Debe responder:

```
Recibido: hola
```

Si no responde:

| Qué ves | Causa |
|---|---|
| `Backend respondió 401` | `WEBHOOK_SECRET` distinto al del backend |
| `Backend respondió 503/502` | Backend dormido o caído: revisa `/health` |
| Nada en pantalla | El mensaje llegó pero `LOG_LEVEL=warn` lo oculta: pon `info` |
| El QR no aparece | Ya hay sesión en `auth/`; bórrala para vincular otro número |

## Operación

- **`auth/` nunca se commitea.** Es la llave del WhatsApp: quien la tenga, controla ese número.
- **El QR se escanea una sola vez.** La sesión sobrevive a reinicios y a cambios de `.env`.
  Volver a escanear crea una identidad nueva, y durante un rato los mensajes entrantes no se
  pueden descifrar (`error in handling message`) porque el otro teléfono aún tiene la lista de
  dispositivos vieja. Si eso pasa: espera dos minutos y pide que te escriban otra vez.
- Si el teléfono cierra la sesión desde *Dispositivos vinculados*, el proceso termina
  a propósito: hay que borrar `auth/` y volver a escanear.
- El puente reconecta solo, con espera creciente, cuando se cae la red.
- Los grupos y los estados se descartan: no son conversaciones de venta.
