// Un solo lugar para hablar con el backend.
// Ventajas: el manejo de errores es idéntico en todas partes y no hay
// forma de olvidarse del tiempo máximo de espera.

const TIEMPO_MAXIMO_MS = 15000

export async function pedir(url, { method = 'GET', body } = {}) {
  const respuesta = await fetch(url, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(TIEMPO_MAXIMO_MS),
  })

  // Si el proxy devuelve HTML (backend caído), esto queda en null
  // y quien llama sabe que no está hablando con la API.
  const cuerpo = await respuesta.json().catch(() => null)

  return { ok: respuesta.ok, status: respuesta.status, cuerpo }
}
