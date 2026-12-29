import { useEffect, useState, type FormEvent } from 'react'
import { fecha, formatoFecha, obtenerTraza } from '../api'
import { useDatos } from '../useDatos'
import { Encabezado, Nivel, Tipo } from '../ui'

export default function Traza({ id }: { id: string }) {
  const [texto, setTexto] = useState(id)
  useEffect(() => setTexto(id), [id])

  function buscar(e: FormEvent) {
    e.preventDefault()
    location.hash = `#/traza/${encodeURIComponent(texto.trim())}`
  }

  return (
    <>
      <Encabezado titulo="Traza" texto="El recorrido de una operación a través de los microservicios." />
      <form className="tarjeta filtros" onSubmit={buscar}>
        <label>
          correlation_id
          <input className="ancho" value={texto} onChange={(e) => setTexto(e.target.value)} required />
        </label>
        <button type="submit" className="principal">Buscar</button>
      </form>
      {id ? <Linea key={id} id={id} /> : <p>Escribe un identificador o ábrelo desde el explorador.</p>}
    </>
  )
}

function Linea({ id }: { id: string }) {
  const { datos, error } = useDatos(() => obtenerTraza(id), id)
  if (error) return <p className="error" role="alert">{error}</p>
  if (!datos) return <p>Cargando…</p>

  const inicio = fecha(datos.flujo[0].timestamp).getTime()
  const transcurrido = (iso: string) => {
    const ms = fecha(iso).getTime() - inicio
    return ms < 1000 ? `+${ms} ms` : `+${(ms / 1000).toLocaleString('es-CO', { maximumFractionDigits: 1 })} s`
  }

  return (
    <>
      <dl className="resumen-traza">
        <div><dt>Eventos</dt><dd>{datos.total_eventos}</dd></div>
        <div><dt>Duración</dt><dd>{transcurrido(datos.flujo[datos.flujo.length - 1].timestamp).slice(1)}</dd></div>
        <div><dt>Servicios</dt><dd>{new Set(datos.flujo.map((l) => l.service)).size}</dd></div>
        <div><dt>Inicio</dt><dd>{formatoFecha(datos.flujo[0].timestamp)}</dd></div>
      </dl>
      {datos.total_eventos > datos.flujo.length && (
        <p role="status">Se muestran los primeros {datos.flujo.length} de {datos.total_eventos} eventos.</p>
      )}
      <ol className="linea">
        {datos.flujo.map((log) => (
          <li key={log.id} className={log.severity}>
            <span className="tiempo">{transcurrido(log.timestamp)}</span>
            <div className="tarjeta">
              <div>
                <Tipo valor={log.type} />
                <strong>{log.service}</strong>
                <Nivel valor={log.severity} />
              </div>
            <details>
              <summary>Detalle</summary>
              <pre>{JSON.stringify(log.detail, null, 2)}</pre>
            </details>
            </div>
          </li>
        ))}
      </ol>
    </>
  )
}
