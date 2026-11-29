/**
 * Smart Sun · Puente de WhatsApp
 *
 * Qué hace: escucha los mensajes que llegan al número de Smart Sun, los manda
 * al backend y devuelve la respuesta que el backend produzca.
 *
 * Qué NO hace: pensar. Toda la lógica vive en FastAPI. Aquí solo hay tubería:
 * conectar, recibir, reenviar, enviar.
 *
 * Por qué el puente inicia las llamadas y nunca las recibe: así el TV Box no
 * necesita IP pública ni abrir puertos en la casa de José.
 */

import 'dotenv/config'
import makeWASocket, {
  DisconnectReason,
  downloadMediaMessage,
  fetchLatestBaileysVersion,
  useMultiFileAuthState,
} from '@whiskeysockets/baileys'
import pino from 'pino'
import qrcode from 'qrcode-terminal'

const logger = pino({ level: process.env.LOG_LEVEL || 'warn' })

const BACKEND_URL = process.env.BACKEND_URL?.replace(/\/$/, '')
const WEBHOOK_SECRET = process.env.WEBHOOK_SECRET
const SESSION_DIR = process.env.WA_SESSION_DIR || 'auth'

// Render free puede tardar hasta un minuto en despertar.
const TIMEOUT_MS = 60_000
const ESPERA_MAXIMA_MS = 30_000

let reintentos = 0
let cerrando = false

function validarConfiguracion() {
  const faltan = []
  if (!BACKEND_URL) faltan.push('BACKEND_URL')
  if (!WEBHOOK_SECRET) faltan.push('WEBHOOK_SECRET')
  if (faltan.length > 0) {
    console.error(`Falta configuración en .env: ${faltan.join(', ')}`)
    process.exit(1)
  }
}

/** Extrae texto de los formatos más comunes de WhatsApp. */
function extraerTexto(mensaje) {
  return (
    mensaje?.conversation ||
    mensaje?.extendedTextMessage?.text ||
    mensaje?.imageMessage?.caption ||
    ''
  )
}

/** Filtra lo que no debe llegar al agente: grupos, estados, difusiones. */
function esConversacionPrivada(jid) {
  if (!jid) return false
  return !jid.endsWith('@g.us') && jid !== 'status@broadcast'
}

/**
 * Devuelve el número real del remitente.
 *
 * WhatsApp migró a "LID": el chat puede venir identificado con un número
 * interno (@lid) en vez del teléfono. En esos casos, el teléfono real viaja
 * en `remoteJidAlt` o `senderPn`. Si no aparece ninguno, se usa el LID:
 * es mejor un identificador estable que nada.
 */
function numeroDelRemitente(mensaje, jid) {
  const candidatos = [mensaje.key?.senderPn, mensaje.key?.remoteJidAlt, jid]
  const conTelefono = candidatos.find((c) => c?.endsWith('@s.whatsapp.net'))
  const elegido = conTelefono ?? jid
  return elegido.split('@')[0]
}

async function enviarAlBackend(datos) {
  const respuesta = await fetch(`${BACKEND_URL}/api/webhooks/whatsapp`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Webhook-Secret': WEBHOOK_SECRET,
    },
    body: JSON.stringify(datos),
    signal: AbortSignal.timeout(TIMEOUT_MS),
  })

  if (!respuesta.ok) {
    console.error(`Backend respondió ${respuesta.status}`)
    return null
  }

  return respuesta.json()
}

// --- Archivos: la foto o el PDF de la planilla ------------------------

async function enviarArchivoAlBackend(sock, mensaje, jid, mime) {
  const contenido = await downloadMediaMessage(
    mensaje,
    'buffer',
    {},
    { logger, reuploadRequest: sock.updateMediaMessage },
  )

  const respuesta = await fetch(`${BACKEND_URL}/api/webhooks/whatsapp/media`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Webhook-Secret': WEBHOOK_SECRET,
    },
    body: JSON.stringify({
      from: numeroDelRemitente(mensaje, jid),
      mime,
      datos: contenido.toString('base64'),
      message_id: mensaje.key?.id ?? null,
    }),
    signal: AbortSignal.timeout(TIMEOUT_MS),
  })

  if (!respuesta.ok) {
    console.error(`Backend respondió ${respuesta.status} al archivo`)
    return null
  }
  return respuesta.json()
}

// --- Buzón de salida -------------------------------------------------
// El backend no puede enviar WhatsApp: deja el mensaje en una cola y aquí
// se recoge cada pocos segundos. Es lo que permite que el agente escriba
// primero, a un contacto que José le pasó.

let socketActivo = null
let temporizador = null
let consultando = false

async function confirmar(ids, ok, error) {
  try {
    await fetch(`${BACKEND_URL}/api/outbox/confirmar`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Webhook-Secret': WEBHOOK_SECRET,
      },
      body: JSON.stringify({ ids, ok, error }),
      signal: AbortSignal.timeout(20000),
    })
  } catch {
    // Si no se confirma, el mensaje queda "enviando" y no se reenvía.
    // Preferimos un hueco a un mensaje duplicado.
  }
}

async function revisarBuzon() {
  if (!socketActivo || consultando) return
  consultando = true

  try {
    const respuesta = await fetch(`${BACKEND_URL}/api/outbox/pendientes?limite=5`, {
      headers: { 'X-Webhook-Secret': WEBHOOK_SECRET },
      signal: AbortSignal.timeout(20000),
    })
    if (!respuesta.ok) {
      // Antes esto era silencioso: un 401 o un 404 dejaban el buzón mudo.
      console.warn(`Buzón: el backend respondió ${respuesta.status}`)
      return
    }

    const { items } = await respuesta.json()
    for (const mensaje of items ?? []) {
      const jid = `${String(mensaje.phone).replace('+', '')}@s.whatsapp.net`
      try {
        await socketActivo.sendMessage(jid, { text: mensaje.body })
        await confirmar([mensaje.id], true)
        console.log(`Mensaje saliente enviado a ${mensaje.phone}`)
      } catch (error) {
        await confirmar([mensaje.id], false, error?.message ?? 'error al enviar')
        console.error(`No se pudo enviar a ${mensaje.phone}:`, error?.message)
      }
    }
  } catch (error) {
    // Backend dormido o sin red: se reintenta en el siguiente ciclo,
    // pero se avisa una vez para que no parezca que no pasa nada.
    console.warn('Buzón: no se pudo consultar (', error?.message, ')')
  } finally {
    consultando = false
  }
}

function iniciarBuzon() {
  if (temporizador) return
  temporizador = setInterval(revisarBuzon, 10_000)
  revisarBuzon()
}

function programarReconexion(motivo) {
  if (cerrando) return
  const espera = Math.min(ESPERA_MAXIMA_MS, 2_000 * 2 ** reintentos)
  reintentos += 1
  console.warn(`Desconectado (${motivo}). Reintento en ${espera / 1000}s.`)
  setTimeout(iniciar, espera)
}

async function iniciar() {
  const { state, saveCreds } = await useMultiFileAuthState(SESSION_DIR)
  const { version } = await fetchLatestBaileysVersion()

  const sock = makeWASocket({
    version,
    auth: state,
    logger,
    markOnlineOnConnect: false,
  })

  socketActivo = sock
  sock.ev.on('creds.update', saveCreds)

  sock.ev.on('connection.update', ({ connection, lastDisconnect, qr }) => {
    if (qr) {
      console.log('\nEscanea este código con el WhatsApp del número nuevo:\n')
      qrcode.generate(qr, { small: true })
    }

    if (connection === 'open') {
      reintentos = 0
      console.log('Conectado a WhatsApp. Esperando mensajes…')
      iniciarBuzon()
    }

    if (connection === 'close') {
      const codigo = lastDisconnect?.error?.output?.statusCode

      // loggedOut = alguien cerró la sesión desde el teléfono. Reintentar no sirve.
      if (codigo === DisconnectReason.loggedOut) {
        console.error('Sesión cerrada desde el teléfono. Borra auth/ y vuelve a escanear.')
        process.exit(1)
      }

      programarReconexion(codigo ?? 'sin código')
    }
  })

  sock.ev.on('messages.upsert', async ({ messages, type }) => {
    if (type !== 'notify') return

    for (const mensaje of messages ?? []) {
      try {
        const jid = mensaje.key?.remoteJid

        // fromMe evita que el bot se conteste a sí mismo en un bucle infinito.
        if (!mensaje.message || mensaje.key?.fromMe) continue
        if (!esConversacionPrivada(jid)) continue

        const texto = extraerTexto(mensaje.message).trim()
        const imagen = mensaje.message?.imageMessage
        const documento = mensaje.message?.documentMessage

        if (texto) {
          const respuesta = await enviarAlBackend({
            from: numeroDelRemitente(mensaje, jid),
            text: texto,
            name: mensaje.pushName ?? null,
            message_id: mensaje.key?.id ?? null,
          })

          if (respuesta?.reply) {
            await sock.sendMessage(jid, { text: respuesta.reply })
          }
          continue
        }

        if (imagen || documento) {
          // Solo planillas: imágenes y PDF. Un video no se procesa.
          const mime = imagen?.mimetype ?? documento?.mimetype ?? ''
          const admitido = mime.startsWith('image/') || mime === 'application/pdf'
          if (!admitido) continue

          const respuesta = await enviarArchivoAlBackend(sock, mensaje, jid, mime)
          if (respuesta?.reply) {
            await sock.sendMessage(jid, { text: respuesta.reply })
          }
        }
      } catch (error) {
        // Un mensaje que falla no debe tumbar el puente.
        console.error('Error procesando mensaje:', error?.message ?? error)
      }
    }
  })
}

for (const señal of ['SIGINT', 'SIGTERM']) {
  process.on(señal, () => {
    cerrando = true
    console.log('\nCerrando puente…')
    process.exit(0)
  })
}

validarConfiguracion()
iniciar().catch((error) => {
  console.error('No se pudo iniciar el puente:', error)
  process.exit(1)
})
