import { useRef, useState } from 'react'
import { pedir } from './api'

export default function Login({ onEntrar }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  const campo = useRef(null)

  async function enviar(evento) {
    evento.preventDefault() // sin esto, el navegador recarga la página
    if (enviando || !password) return

    setEnviando(true)
    setError('')

    try {
      const { ok, status } = await pedir('/api/auth/login', {
        method: 'POST',
        body: { password },
      })

      if (ok) {
        setPassword('')
        onEntrar()
        return
      }

      // El error se muestra pero NO se borra lo escrito.
      setError(
        status === 401
          ? 'Contraseña incorrecta.'
          : `No se pudo iniciar sesión (código ${status}).`,
      )
      campo.current?.select()
    } catch {
      setError('Sin conexión con el servidor. Intenta de nuevo.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <main className="panel centrado">
      <div className="tarjeta-login">
        <header className="cabecera">
          <h1>Smart Sun</h1>
          <p className="subtitulo">Panel de interesados</p>
        </header>

        <form onSubmit={enviar} className="formulario">
          <label htmlFor="password">Contraseña</label>
          <input
            id="password"
            ref={campo}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            autoFocus
            disabled={enviando}
          />

          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}

          <button type="submit" className="boton" disabled={enviando || !password}>
            {enviando ? 'Entrando…' : 'Entrar'}
          </button>
        </form>
      </div>
    </main>
  )
}
