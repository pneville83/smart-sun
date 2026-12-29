import { useCallback, useEffect, useState } from 'react'
import { pedir } from './api'

const ETIQUETAS = {
  nuevo: 'Nuevo',
  contactado: 'Contactado',
  visita_agendada: 'Visita agendada',
  visita_hecha: 'Visita hecha',
  cotizado: 'Cotizado',
  ganado: 'Ganado',
  perdido: 'Perdido',
}

function formatearFecha(valor) {
  if (!valor) return '—'
  return new Date(valor).toLocaleDateString('es-EC', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

export default function Leads({ onSalir, onMarketing }) {
  const [items, setItems] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')

  const cargar = useCallback(async () => {
    try {
      // Primer paso: la petición. Nada de setState síncrono antes del await.
      const { ok, status, cuerpo } = await pedir('/api/leads')

      // La sesión pudo caducar mientras la página estaba abierta.
      if (status === 401) {
        onSalir()
        return
      }
      if (!ok) {
        setError(`No se pudieron cargar los interesados (código ${status}).`)
        return
      }
      setItems(Array.isArray(cuerpo?.items) ? cuerpo.items : [])
    } catch {
      setError('Sin conexión con el servidor.')
    } finally {
      setCargando(false)
    }
  }, [onSalir])

  useEffect(() => {
    // Los setState de `cargar` ocurren después del await, nunca de forma
    // síncrona en el efecto. La regla no distingue ese caso (falso positivo).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    cargar()
  }, [cargar])

  function reintentar() {
    setCargando(true)
    setError('')
    cargar()
  }

  async function salir() {
    try {
      await pedir('/api/auth/logout', { method: 'POST' })
    } finally {
      onSalir()
    }
  }

  return (
    <main className="panel">
      <header className="cabecera fila">
        <div>
          <h1>SunSmart</h1>
          <p className="subtitulo">Panel de interesados</p>
        </div>
        <div className="fila-acciones">
          <button className="boton secundario" onClick={onMarketing}>
            Marketing
          </button>
          <button className="boton secundario" onClick={salir}>
            Salir
          </button>
        </div>
      </header>

      {cargando && <p className="tenue">Cargando interesados…</p>}

      {!cargando && error && (
        <div className="aviso-caja">
          <p className="error">{error}</p>
          <button className="boton" onClick={reintentar}>
            Reintentar
          </button>
        </div>
      )}

      {!cargando && !error && items.length === 0 && (
        <div className="vacio">
          <p className="vacio-titulo">Todavía no hay interesados</p>
          <p className="tenue">
            Cuando el agente reciba el primero, aparecerá aquí con su estado y su visita.
          </p>
        </div>
      )}

      {!cargando && !error && items.length > 0 && (
        <ul className="lista">
          {items.map((lead) => (
            <li key={lead.id} className="fila-lead">
              <div className="datos-lead">
                <p className="nombre">{lead.full_name || lead.phone || lead.email}</p>
                <p className="tenue pequeño">
                  {lead.phone || lead.email || '—'} · {formatearFecha(lead.created_at)}
                </p>
              </div>
              <span className={`etiqueta ${lead.status}`}>
                {ETIQUETAS[lead.status] || lead.status}
              </span>
            </li>
          ))}
        </ul>
      )}

      <p className="pie">José ve aquí a quién llamar, en qué estado está y desde cuándo.</p>
    </main>
  )
}
