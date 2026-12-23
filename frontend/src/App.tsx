import { lazy, Suspense, useEffect, useState, type FormEvent } from 'react'
import { claveGuardada, comprobarClave, guardarClave, olvidarClave } from './api'
import Explorador from './pages/Explorador'
import Traza from './pages/Traza'
import { Icono } from './ui'
import BotonTema from './Tema'

// Las gráficas pesan casi todo el panel: se descargan solo al abrir el resumen.
const Resumen = lazy(() => import('./pages/Resumen'))

// Rutas con hash (#/resumen): funcionan sin configurar nada en el servidor.
function useRuta() {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const alCambiar = () => setHash(location.hash)
    addEventListener('hashchange', alCambiar)
    return () => removeEventListener('hashchange', alCambiar)
  }, [])
  const [, seccion = 'resumen', parametro = ''] = hash.split('/')
  return { seccion, parametro: decodeURIComponent(parametro) }
}

export default function App() {
  const [dentro, setDentro] = useState(() => claveGuardada() !== null)
  const { seccion, parametro } = useRuta()

  if (!dentro) return <Acceso alEntrar={() => setDentro(true)} />

  return (
    <div className="marco">
      <aside>
        <Marca />
        <nav>
          {([
            ['resumen', 'Resumen'],
            ['logs', 'Explorador'],
            ['traza', 'Traza'],
          ] as const).map(([ruta, nombre]) => (
            <a key={ruta} href={`#/${ruta}`} aria-current={seccion === ruta ? 'page' : undefined}>
              <Icono nombre={ruta} />
              {nombre}
            </a>
          ))}
        </nav>
        <BotonTema />
        <button
          className="salir"
          onClick={() => {
            olvidarClave()
            setDentro(false)
          }}
        >
          <Icono nombre="salir" />
          Salir
        </button>
      </aside>
      <main>
        <Suspense fallback={<p>Cargando…</p>}>
          {seccion === 'logs' ? <Explorador /> : seccion === 'traza' ? <Traza id={parametro} /> : <Resumen />}
        </Suspense>
      </main>
    </div>
  )
}

function Marca() {
  return (
    <div className="marca">
      <span><Icono nombre="pulso" /></span>
      NexLog
    </div>
  )
}

function Acceso({ alEntrar }: { alEntrar: () => void }) {
  const [clave, setClave] = useState('')
  const [error, setError] = useState('')

  async function entrar(e: FormEvent) {
    e.preventDefault()
    try {
      await comprobarClave(clave)
      guardarClave(clave)
      alEntrar()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <div className="portada">
      <BotonTema />
      <form className="acceso" onSubmit={entrar}>
        <Marca />
        <p>Observabilidad y trazabilidad de operaciones financieras.</p>
        <label>
          Clave de lectura
          <input type="password" value={clave} onChange={(e) => setClave(e.target.value)} autoFocus required />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="submit" className="principal">Entrar</button>
      </form>
    </div>
  )
}
