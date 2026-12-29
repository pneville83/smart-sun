import { useCallback, useEffect, useState } from 'react'
import { pedir } from './api'

const PLATAFORMAS = [
  { id: 'facebook', nombre: 'Facebook' },
  { id: 'instagram', nombre: 'Instagram' },
  { id: 'x', nombre: 'X' },
  { id: 'tiktok', nombre: 'TikTok' },
]

function formatearFecha(valor) {
  if (!valor) return '—'
  return new Date(valor).toLocaleString('es-EC', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function Marketing({ onSalir, onLeads }) {
  const [cuentas, setCuentas] = useState([])
  const [posts, setPosts] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  const [form, setForm] = useState({
    platform: 'facebook',
    handle: '',
    account_id: '',
    status: 'pendiente',
  })

  const cargar = useCallback(async () => {
    try {
      const [rc, rp] = await Promise.all([
        pedir('/api/marketing/accounts'),
        pedir('/api/marketing/posts'),
      ])
      if (rc.status === 401 || rp.status === 401) {
        onSalir()
        return
      }
      if (!rc.ok || !rp.ok) {
        setError('No se pudo cargar el marketing (código ' + (rc.status || rp.status) + ').')
        return
      }
      setCuentas(Array.isArray(rc.cuerpo?.items) ? rc.cuerpo.items : [])
      setPosts(Array.isArray(rp.cuerpo?.items) ? rp.cuerpo.items : [])
    } catch {
      setError('Sin conexión con el servidor.')
    } finally {
      setCargando(false)
    }
  }, [onSalir])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    cargar()
  }, [cargar])

  function reintentar() {
    setCargando(true)
    setError('')
    setAviso('')
    cargar()
  }

  async function guardarCuenta(evento) {
    evento.preventDefault()
    setError('')
    setAviso('')
    const existente = cuentas.find((c) => c.platform === form.platform)
    try {
      const r = existente
        ? await pedir(`/api/marketing/accounts/${existente.id}`, {
            method: 'PATCH',
            body: {
              handle: form.handle || null,
              account_id: form.account_id || null,
              status: form.status,
            },
          })
        : await pedir('/api/marketing/accounts', {
            method: 'POST',
            body: {
              platform: form.platform,
              handle: form.handle || null,
              account_id: form.account_id || null,
              status: form.status,
            },
          })
      if (!r.ok) {
        setError('No se pudo guardar la cuenta (código ' + r.status + ').')
        return
      }
      setAviso('Cuenta guardada. El switch ya usa esta configuración.')
      cargar()
    } catch {
      setError('Sin conexión con el servidor.')
    }
  }

  async function ejecutar(accion) {
    setError('')
    setAviso('')
    try {
      const r = await pedir(accion, { method: 'POST' })
      if (!r.ok) {
        setError('No se pudo ejecutar (código ' + r.status + ').')
        return
      }
      if (accion.endsWith('/run')) {
        setAviso(
          `Director: ${r.cuerpo?.creados ?? 0} borradores nuevos, ` +
            `${r.cuerpo?.existentes ?? 0} ya existían. ` +
            (r.cuerpo?.avisado_a_jose ? 'Resumen enviado a José.' : 'Sin aviso a José.'),
        )
      } else {
        setAviso(
          `Director: ${r.cuerpo?.creados ?? 0} borradores nuevos, ` +
            `${r.cuerpo?.existentes ?? 0} ya existían.`,
        )
      }
      cargar()
    } catch {
      setError('Sin conexión con el servidor.')
    }
  }

  async function cambiarEstado(post, status) {
    try {
      const r = await pedir(`/api/marketing/posts/${post.id}`, {
        method: 'PATCH',
        body: { status },
      })
      if (!r.ok) {
        setError('No se pudo actualizar el post (código ' + r.status + ').')
        return
      }
      setPosts((actuales) =>
        actuales.map((p) => (p.id === post.id ? { ...p, status } : p)),
      )
    } catch {
      setError('Sin conexión con el servidor.')
    }
  }

  async function generarCreativos() {
    setError('')
    setAviso('')
    try {
      const r = await pedir('/api/marketing/posts/creatives', { method: 'POST' })
      if (!r.ok) {
        setError('No se pudieron generar las imágenes (código ' + r.status + ').')
        return
      }
      setAviso(
        `Creativo: ${r.cuerpo?.generados ?? 0} imágenes generadas` +
          (r.cuerpo?.errores?.length ? `, ${r.cuerpo.errores.length} con error.` : '.'),
      )
      cargar()
    } catch {
      setError('Sin conexión con el servidor.')
    }
  }

  const pendientes = posts.filter((p) => p.status === 'pendiente_aprobacion')

  return (
    <main className="panel">
      <header className="cabecera fila">
        <div>
          <h1>SunSmart</h1>
          <p className="subtitulo">Marketing · Director y contenido</p>
        </div>
        <div className="fila-acciones">
          <button className="boton secundario" onClick={onLeads}>
            Interesados
          </button>
          <button className="boton secundario" onClick={onSalir}>
            Salir
          </button>
        </div>
      </header>

      {cargando && <p className="tenue">Cargando marketing…</p>}

      {error && (
        <div className="aviso-caja">
          <p className="error">{error}</p>
          <button className="boton" onClick={reintentar}>
            Reintentar
          </button>
        </div>
      )}

      {aviso && <div className="aviso-caja"><p>{aviso}</p></div>}

      {!cargando && (
        <>
          <section className="bloque">
            <h2>Switch de redes</h2>
            <p className="tenue">
              Cada plataforma tiene una fila. Para cambiar de página o cuenta, actualice
              aquí el handle y el ID; el código no se toca.
            </p>

            <form className="form-fila" onSubmit={guardarCuenta}>
              <select
                value={form.platform}
                onChange={(e) => setForm({ ...form, platform: e.target.value })}
              >
                {PLATAFORMAS.map((p) => (
                  <option key={p.id} value={p.id}>{p.nombre}</option>
                ))}
              </select>
              <input
                placeholder="@usuario"
                value={form.handle}
                onChange={(e) => setForm({ ...form, handle: e.target.value })}
              />
              <input
                placeholder="ID de la cuenta"
                value={form.account_id}
                onChange={(e) => setForm({ ...form, account_id: e.target.value })}
              />
              <select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
              >
                <option value="pendiente">Pendiente</option>
                <option value="activo">Activa</option>
                <option value="pausa">Pausa</option>
              </select>
              <button className="boton" type="submit">Guardar cuenta</button>
            </form>

            {cuentas.length === 0 ? (
              <p className="tenue">Todavía no hay cuentas configuradas.</p>
            ) : (
              <ul className="lista">
                {cuentas.map((c) => (
                  <li key={c.id} className="fila-lead">
                    <div className="datos-lead">
                      <p className="nombre">{c.platform} {c.handle ? `· ${c.handle}` : ''}</p>
                      <p className="tenue pequeño">ID: {c.account_id || '—'}</p>
                    </div>
                    <span className="etiqueta">{c.status}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="bloque">
            <h2>Contenido · {pendientes.length} pendientes</h2>
            <div className="fila-acciones">
              <button className="boton" onClick={() => ejecutar('/api/marketing/posts/seed')}>
                Generar 7 días de borradores
              </button>
              <button className="boton secundario" onClick={() => ejecutar('/api/marketing/run')}>
                Generar y avisar a José
              </button>
              <button className="boton" onClick={generarCreativos}>
                Generar imágenes (Creativo)
              </button>
            </div>

            {posts.length === 0 ? (
              <p className="tenue">
                No hay borradores. Pulse “Generar 7 días de borradores” para crear el plan.
              </p>
            ) : (
              <ul className="lista">
                {posts.map((p) => (
                  <li key={p.id} className="tarjeta-post">
                    <div className="fila">
                      <span className="etiqueta">{p.platform}</span>
                      <span className="tenue pequeño">{formatearFecha(p.scheduled_at)}</span>
                    </div>
                    <p className="post-texto">{p.content}</p>
                    {p.media_hint && <p className="tenue pequeño">Media: {p.media_hint}</p>}
                    {p.media_path && (
                      <img
                        className="post-imagen"
                        src={`/api/marketing/posts/${p.id}/image`}
                        alt={`Pieza generada para ${p.platform}`}
                      />
                    )}
                    <div className="fila-acciones">
                      <span className="etiqueta">{p.status}</span>
                      {p.status === 'pendiente_aprobacion' && (
                        <>
                          <button
                            className="boton secundario"
                            onClick={() => cambiarEstado(p, 'aprobado')}
                          >
                            Aprobar
                          </button>
                          <button
                            className="boton secundario"
                            onClick={() => cambiarEstado(p, 'rechazado')}
                          >
                            Rechazar
                          </button>
                        </>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}

      <p className="pie">El Director propone; José aprueba; el agente agendador atiende.</p>
    </main>
  )
}
