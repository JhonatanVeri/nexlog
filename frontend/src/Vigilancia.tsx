import { useState } from 'react'
import { formatoFecha, obtenerAlertas, verificarAuditoria, type Cadena } from './api'
import { useDatos } from './useDatos'

const VENTANAS = [[60, 'Última hora'], [1440, 'Últimas 24 horas'], [10080, 'Últimos 7 días']] as const

export function Alertas() {
  const [minutos, setMinutos] = useState(1440)
  const { datos, error } = useDatos(() => obtenerAlertas(minutos), String(minutos))

  return (
    <section className="tarjeta">
      <div className="filtros">
        <h2>Alertas activas</h2>
        <label>
          Ventana
          <select value={minutos} onChange={(e) => setMinutos(Number(e.target.value))}>
            {VENTANAS.map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}
          </select>
        </label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {datos && datos.alertas.length === 0 && <p>Sin alertas en esta ventana.</p>}
      <ul className="alertas">
        {datos?.alertas.map((a) => (
          <li key={a.regla + a.sujeto}>
            <span className="nivel ERROR">⚠ {a.regla === 'seguridad_usuario' ? 'Seguridad' : 'Errores'}</span>
            <strong>{a.sujeto}</strong>
            {a.total} eventos (umbral {a.umbral}) · último {formatoFecha(a.ultimo)}
          </li>
        ))}
      </ul>
    </section>
  )
}

export function Integridad() {
  const [cadenas, setCadenas] = useState<Cadena[]>()
  const [error, setError] = useState('')
  const [revisando, setRevisando] = useState(false)

  async function revisar() {
    setRevisando(true)
    setError('')
    try {
      setCadenas((await verificarAuditoria()).cadenas)
    } catch (e) {
      setError((e as Error).message)
    }
    setRevisando(false)
  }

  return (
    <section className="tarjeta">
      <div className="filtros">
        <h2>Integridad de la auditoría</h2>
        <button onClick={revisar} disabled={revisando}>{revisando ? 'Verificando…' : 'Verificar ahora'}</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <ul className="alertas">
        {cadenas?.map((c) => (
          <li key={c.tipo}>
            <span className={`nivel ${c.integra ? '' : 'CRITICAL'}`}>{c.integra ? '✓ Íntegra' : '✗ Alterada'}</span>
            <strong>{c.tipo}</strong>
            {c.problema ?? `${c.revisados.toLocaleString('es-CO')} eventos verificados`}
            {c.sin_sello > 0 && ` · ${c.sin_sello} sin sello`}
          </li>
        ))}
      </ul>
    </section>
  )
}
