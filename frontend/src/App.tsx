import { lazy, Suspense, useEffect, useState, type FormEvent } from 'react'
import { claveGuardada, comprobarClave, guardarClave, olvidarClave, SESION_CADUCADA } from './api'
import Explorador from './pages/Explorador'
import Traza from './pages/Traza'
import Sistema from './pages/Sistema'
import Barrera from './Barrera'
import Campana from './Campana'
import { useHash } from './useHash'
import { Icono } from './ui'
import BotonTema from './Tema'

// Las gráficas pesan casi todo el panel: se descargan solo al abrir el resumen.
const Resumen = lazy(() => import('./pages/Resumen'))

export default function App() {
  const [dentro, setDentro] = useState(() => claveGuardada() !== null)
  const [plegada, setPlegada] = useState(() => localStorage.getItem('barra') === 'plegada')
  const { seccion, parametro } = useHash()

  useEffect(() => {
    const salir = () => setDentro(false)
    window.addEventListener(SESION_CADUCADA, salir)
    return () => window.removeEventListener(SESION_CADUCADA, salir)
  }, [])

  if (!dentro) return <Acceso alEntrar={() => setDentro(true)} />

  return (
    <div className={plegada ? 'marco plegada' : 'marco'}>
      <aside>
        <Marca />
        <nav>
          {([
            ['resumen', 'Resumen'],
            ['logs', 'Explorador'],
            ['traza', 'Traza'],
            ['sistema', 'Sistema'],
          ] as const).map(([ruta, nombre]) => (
            <a key={ruta} href={`#/${ruta}`} title={nombre} aria-current={seccion === ruta ? 'page' : undefined}>
              <Icono nombre={ruta} />
              <span className="texto">{nombre}</span>
            </a>
          ))}
        </nav>
        <button
          className="plegar"
          title={plegada ? 'Expandir barra' : 'Contraer barra'}
          aria-pressed={plegada}
          onClick={() => {
            localStorage.setItem('barra', plegada ? 'abierta' : 'plegada')
            setPlegada(!plegada)
          }}
        >
          <Icono nombre="barra" />
          <span className="texto">Contraer barra</span>
        </button>
        <BotonTema />
        <button
          className="salir"
          onClick={() => {
            olvidarClave()
            setDentro(false)
          }}
        >
          <Icono nombre="salir" />
          <span className="texto">Salir</span>
        </button>
      </aside>
      <main>
        <Campana />
        <Barrera key={seccion}>
          <Suspense fallback={<p>Cargando…</p>}>
            {seccion === 'logs' ? <Explorador />
              : seccion === 'traza' ? <Traza id={parametro} />
              : seccion === 'sistema' ? <Sistema />
              : <Resumen />}
          </Suspense>
        </Barrera>
      </main>
    </div>
  )
}

function Marca() {
  return (
    <div className="marca">
      <span><Icono nombre="pulso" /></span>
      <b className="texto">NexLog</b>
    </div>
  )
}

function Acceso({ alEntrar }: { alEntrar: () => void }) {
  const [clave, setClave] = useState('')
  const [error, setError] = useState('')
  const [entrando, setEntrando] = useState(false)

  async function entrar(e: FormEvent) {
    e.preventDefault()
    if (entrando) return
    setEntrando(true)
    try {
      await comprobarClave(clave)
      guardarClave(clave)
      alEntrar()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setEntrando(false)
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
        <button type="submit" className="principal" disabled={entrando}>{entrando ? 'Comprobando…' : 'Entrar'}</button>
      </form>
    </div>
  )
}
