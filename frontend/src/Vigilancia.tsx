import { useState } from 'react'
import { formatoFecha, obtenerAlertas, verificarAuditoria, type Cadena } from './api'
import { useDatos } from './useDatos'
import { Icono } from './ui'

const VENTANAS = [[60, 'Última hora'], [1440, 'Últimas 24 horas'], [10080, 'Últimos 7 días']] as const

export function Alertas() {
  const [minutos, setMinutos] = useState(1440)
  const { datos, error } = useDatos(() => obtenerAlertas(minutos), String(minutos), 30_000)

  return (
    <section className="tarjeta ancha">
      <div className="titulo">
        <h2>Alertas activas {datos && datos.alertas.length > 0 && <em>{datos.alertas.length}</em>}</h2>
        <label className="oculta">
          Ventana
          <select value={minutos} onChange={(e) => setMinutos(Number(e.target.value))}>
            {VENTANAS.map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}
          </select>
        </label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {datos && datos.alertas.length === 0 && <p className="vacio">Sin alertas en esta ventana.</p>}
      <ul className="alertas">
        {datos?.alertas.map((a) => (
          <li key={a.regla + a.sujeto}>
            <span className="signo"><Icono nombre={a.regla === 'seguridad_usuario' ? 'escudo' : 'alerta'} /></span>
            <div>
              <strong>{a.sujeto}</strong>
              <small>
                {a.total} {a.regla === 'seguridad_usuario' ? 'eventos de seguridad' : 'errores'} · umbral {a.umbral}
              </small>
              <small>Último: {formatoFecha(a.ultimo)}</small>
            </div>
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
    <section className="tarjeta ancha">
      <div className="titulo">
        <div>
          <h2>Integridad de la auditoría</h2>
          <p className="vacio">Comprueba la cadena de sellos de los registros inmutables.</p>
        </div>
        <button className="principal" onClick={revisar} disabled={revisando}>
          {revisando ? 'Verificando…' : 'Verificar ahora'}
        </button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <ul className="cadenas">
        {cadenas?.map((c) => (
          <li key={c.tipo} className={c.integra ? 'bien' : 'mal'}>
            <b>{c.integra ? '✓ Íntegra' : '✗ Alterada'}</b>
            <strong>{c.tipo}</strong>
            <small>
              {c.problema ?? `${c.revisados.toLocaleString('es-CO')} eventos verificados`}
              {c.sin_sello > 0 && ` · ${c.sin_sello} sin sello`}
            </small>
          </li>
        ))}
      </ul>
    </section>
  )
}
