import { useEffect, useState, type FormEvent } from 'react'
import { fecha, formatoFecha, obtenerTraza } from '../api'
import { useDatos } from '../useDatos'

export default function Traza({ id }: { id: string }) {
  const [texto, setTexto] = useState(id)
  useEffect(() => setTexto(id), [id])

  function buscar(e: FormEvent) {
    e.preventDefault()
    location.hash = `#/traza/${encodeURIComponent(texto.trim())}`
  }

  return (
    <>
      <form className="filtros" onSubmit={buscar}>
        <h1>Traza</h1>
        <label>
          correlation_id
          <input className="ancho" value={texto} onChange={(e) => setTexto(e.target.value)} required />
        </label>
        <button type="submit">Buscar</button>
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
      <p>
        {datos.total_eventos} eventos · inicia {formatoFecha(datos.flujo[0].timestamp)}
      </p>
      <ol className="linea">
        {datos.flujo.map((log) => (
          <li key={log._id} className="tarjeta">
            <div>
              <span className="tiempo">{transcurrido(log.timestamp)}</span>
              <strong>{log.type}</strong> {log.service}
              <span className={`nivel ${log.severity}`}>{log.severity}</span>
            </div>
            <details>
              <summary>Detalle</summary>
              <pre>{JSON.stringify(log.detail, null, 2)}</pre>
            </details>
          </li>
        ))}
      </ol>
    </>
  )
}
