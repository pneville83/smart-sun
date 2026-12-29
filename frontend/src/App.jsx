import { useCallback, useEffect, useRef, useState } from 'react'
import { pedir } from './api'
import Login from './Login'
import Leads from './Leads'
import Marketing from './Marketing'
import './App.css'

export default function App() {
  const [estado, setEstado] = useState('cargando')
  const [vista, setVista] = useState('leads')
  const vivo = useRef(true)

  // Una sola función decide el estado. El montaje y el botón "Reintentar"
  // llaman a la misma, así no se pueden desincronizar.
  const averiguarSesion = useCallback(async () => {
    try {
      const { cuerpo } = await pedir('/api/auth/me')
      if (!vivo.current) return
      setEstado(cuerpo?.authenticated ? 'autenticado' : 'anonimo')
    } catch {
      // No llegamos al backend: no es "no autenticado", es otra cosa.
      if (vivo.current) setEstado('sin-conexion')
    }
  }, [])

  function reintentar() {
    vivo.current = true
    setEstado('cargando')
    averiguarSesion()
  }

  useEffect(() => {
    vivo.current = true
    // Los setState de `averiguarSesion` ocurren después del await, nunca
    // de forma síncrona. La regla no distingue ese caso (falso positivo).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    averiguarSesion()
    return () => {
      // StrictMode monta, desmonta y vuelve a montar: el flag se reactiva.
      vivo.current = false
    }
  }, [averiguarSesion])

  if (estado === 'cargando') {
    return (
      <main className="panel centrado">
        <p className="tenue">Conectando…</p>
      </main>
    )
  }

  if (estado === 'sin-conexion') {
    return (
      <main className="panel centrado">
        <div className="aviso-caja">
          <h1>Sin conexión</h1>
          <p className="tenue">
            No se pudo hablar con el servidor. Revisa tu conexión o intenta de nuevo
            en un momento.
          </p>
          <button className="boton" onClick={reintentar}>
            Reintentar
          </button>
        </div>
      </main>
    )
  }

  if (estado === 'anonimo') {
    return <Login onEntrar={() => setEstado('autenticado')} />
  }

  if (vista === 'marketing') {
    return (
      <Marketing
        onSalir={() => setEstado('anonimo')}
        onLeads={() => setVista('leads')}
      />
    )
  }

  return (
    <Leads
      onSalir={() => setEstado('anonimo')}
      onMarketing={() => setVista('marketing')}
    />
  )
}
