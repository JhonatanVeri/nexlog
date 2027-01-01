import { Fragment, useRef, useState } from 'react'
import { exportarLogs, formatoFecha, limiteDelDia, listarLogs, SEVERIDADES, TIPOS } from '../api'
import { useDatos } from '../useDatos'
import { reemplazarConsulta, useHash } from '../useHash'
import { Encabezado, Nivel, Tipo } from '../ui'

const POR_PAGINA = 20
const MAXIMO_CSV = 10_000
const VACIO = { type: '', severity: '', service: '', user_id: '', correlation_id: '', desde: '', hasta: '' }

export default function Explorador() {
  // Los filtros viven en la URL: una búsqueda se puede recargar o compartir.
  const q = new URLSearchParams(useHash().consulta)
  const filtros = Object.fromEntries(Object.keys(VACIO).map((c) => [c, q.get(c) ?? ''])) as typeof VACIO
  const pagina = Math.max(0, (Number(q.get('pagina')) || 1) - 1)
  const [aviso, setAviso] = useState('')
  const [abierto, setAbierto] = useState('')
  // Cursores de las páginas ya vistas con estos filtros. Al recargar se usa el salto.
  const cursores = useRef({ filtros: '', de: new Map<number, string>() })
  const huella = JSON.stringify(filtros)
  const { datos, error, cargando } = useDatos(
    async () => {
      if (cursores.current.filtros !== huella) cursores.current = { filtros: huella, de: new Map() }
      const { de } = cursores.current
      const r = await listarLogs(paraLaApi(filtros), pagina * POR_PAGINA, POR_PAGINA, de.get(pagina))
      if (r.siguiente) de.set(pagina + 1, r.siguiente)
      return r
    },
    JSON.stringify([filtros, pagina]),
  )

  function escribir(nuevos: typeof VACIO, nuevaPagina = 0) {
    const consulta = new URLSearchParams(Object.entries(nuevos).filter(([, v]) => v))
    if (nuevaPagina > 0) consulta.set('pagina', String(nuevaPagina + 1))
    setAviso('')
    reemplazarConsulta('logs', consulta)
  }
  const filtrar = (campo: keyof typeof VACIO, valor: string) => escribir({ ...filtros, [campo]: valor })
  const setPagina = (n: number) => escribir(filtros, n)

  async function exportar() {
    setAviso('Preparando el archivo…')
    try {
      const { archivo, total } = await exportarLogs(paraLaApi(filtros))
      const enlace = document.createElement('a')
      enlace.href = URL.createObjectURL(archivo)
      enlace.download = 'nexlog.csv'
      enlace.click()
      URL.revokeObjectURL(enlace.href)
      setAviso(total > MAXIMO_CSV
        ? `Se exportaron los ${MAXIMO_CSV.toLocaleString('es-CO')} más recientes de ${total.toLocaleString('es-CO')}. Acota los filtros para el resto.`
        : '')
    } catch (e) {
      setAviso(`No se pudo exportar: ${(e as Error).message}`)
    }
  }

  const paginas = Math.max(1, Math.ceil((datos?.total ?? 0) / POR_PAGINA))

  return (
    <>
      <Encabezado titulo="Explorador" texto="Busca y filtra cada evento registrado.">
        <div className="acciones">
          <button onClick={() => escribir(VACIO)}>Limpiar filtros</button>
          <button className="principal" onClick={exportar} disabled={!datos?.total}>Exportar CSV</button>
        </div>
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
      {aviso && <p className="vacio" role="status">{aviso}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {datos && (
        <div className="tarjeta desplazable tabla" style={{ opacity: cargando ? 0.6 : 1 }}>
          <table>
            <thead>
              <tr><th>Fecha</th><th>Tipo</th><th>Severidad</th><th>Servicio</th><th>Usuario</th><th>Traza</th></tr>
            </thead>
            <tbody>
              {datos.data.map((log) => (
                <Fragment key={log.id}>
                  <tr>
                    <td>
                      <button className="enlace" aria-expanded={abierto === log.id}
                        onClick={() => setAbierto(abierto === log.id ? '' : log.id)}>
                        {formatoFecha(log.timestamp)}
                      </button>
                    </td>
                    <td><Tipo valor={log.type} /></td>
                    <td><Nivel valor={log.severity} /></td>
                    <td>{log.service}</td>
                    <td>{log.user_id}</td>
                    <td><a className="mono" href={`#/traza/${encodeURIComponent(log.correlation_id)}`}>{log.correlation_id}</a></td>
                  </tr>
                  {abierto === log.id && (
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

function paraLaApi({ desde, hasta, ...resto }: typeof VACIO) {
  return { ...resto, from_date: limiteDelDia(desde), to_date: limiteDelDia(hasta, true) }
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
