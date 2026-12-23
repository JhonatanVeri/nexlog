import { Fragment, useState } from 'react'
import { formatoFecha, limiteDelDia, listarLogs, SEVERIDADES, TIPOS } from '../api'
import { useDatos } from '../useDatos'
import { Encabezado, Nivel, Tipo } from '../ui'

const POR_PAGINA = 20
const VACIO = { type: '', severity: '', service: '', user_id: '', correlation_id: '', desde: '', hasta: '' }

export default function Explorador() {
  const [filtros, setFiltros] = useState(VACIO)
  const [pagina, setPagina] = useState(0)
  const [abierto, setAbierto] = useState('')
  const { datos, error, cargando } = useDatos(
    () => {
      const { desde, hasta, ...resto } = filtros
      const consulta = { ...resto, from_date: limiteDelDia(desde), to_date: limiteDelDia(hasta, true) }
      return listarLogs(consulta, pagina * POR_PAGINA, POR_PAGINA)
    },
    JSON.stringify([filtros, pagina]),
  )

  function filtrar(campo: keyof typeof VACIO, valor: string) {
    setFiltros({ ...filtros, [campo]: valor })
    setPagina(0)
  }

  const paginas = Math.max(1, Math.ceil((datos?.total ?? 0) / POR_PAGINA))

  return (
    <>
      <Encabezado titulo="Explorador" texto="Busca y filtra cada evento registrado.">
        <button onClick={() => { setFiltros(VACIO); setPagina(0) }}>Limpiar filtros</button>
      </Encabezado>
      <div className="tarjeta filtros">
        <Selector nombre="Tipo" valor={filtros.type} opciones={TIPOS} alElegir={(v) => filtrar('type', v)} />
        <Selector nombre="Severidad" valor={filtros.severity} opciones={SEVERIDADES} alElegir={(v) => filtrar('severity', v)} />
        <label>
          Servicio
          <input value={filtros.service} onChange={(e) => filtrar('service', e.target.value.trim())} />
        </label>
        <label>
          Usuario
          <input value={filtros.user_id} onChange={(e) => filtrar('user_id', e.target.value.trim())} />
        </label>
        <label>
          correlation_id
          <input value={filtros.correlation_id} onChange={(e) => filtrar('correlation_id', e.target.value.trim())} />
        </label>
        <label>
          Desde
          <input type="date" value={filtros.desde} onChange={(e) => filtrar('desde', e.target.value)} />
        </label>
        <label>
          Hasta
          <input type="date" value={filtros.hasta} onChange={(e) => filtrar('hasta', e.target.value)} />
        </label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {datos && (
        <div className="tarjeta desplazable tabla" style={{ opacity: cargando ? 0.6 : 1 }}>
          <table>
            <thead>
              <tr><th>Fecha</th><th>Tipo</th><th>Severidad</th><th>Servicio</th><th>Usuario</th><th>Traza</th></tr>
            </thead>
            <tbody>
              {datos.data.map((log) => (
                <Fragment key={log._id}>
                  <tr>
                    <td>
                      <button className="enlace" aria-expanded={abierto === log._id}
                        onClick={() => setAbierto(abierto === log._id ? '' : log._id)}>
                        {formatoFecha(log.timestamp)}
                      </button>
                    </td>
                    <td><Tipo valor={log.type} /></td>
                    <td><Nivel valor={log.severity} /></td>
                    <td>{log.service}</td>
                    <td>{log.user_id}</td>
                    <td><a className="mono" href={`#/traza/${encodeURIComponent(log.correlation_id)}`}>{log.correlation_id}</a></td>
                  </tr>
                  {abierto === log._id && (
                    <tr><td colSpan={6}><pre>{JSON.stringify(log.detail, null, 2)}</pre></td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
          {datos.data.length === 0 && <p>Ningún evento cumple esos filtros.</p>}
        </div>
      )}
      <div className="paginas">
        <button disabled={pagina === 0} onClick={() => setPagina(pagina - 1)}>Anterior</button>
        <span>Página {pagina + 1} de {paginas} · {(datos?.total ?? 0).toLocaleString('es-CO')} eventos</span>
        <button disabled={pagina + 1 >= paginas} onClick={() => setPagina(pagina + 1)}>Siguiente</button>
      </div>
    </>
  )
}

function Selector({ nombre, valor, opciones, alElegir }: {
  nombre: string
  valor: string
  opciones: readonly string[]
  alElegir: (v: string) => void
}) {
  return (
    <label>
      {nombre}
      <select value={valor} onChange={(e) => alElegir(e.target.value)}>
        <option value="">Todos</option>
        {opciones.map((o) => <option key={o}>{o}</option>)}
      </select>
    </label>
  )
}
